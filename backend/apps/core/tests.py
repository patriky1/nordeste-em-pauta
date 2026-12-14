import os
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from config.banco import banco_da_url


class BancoDaUrlTests(SimpleTestCase):
    def test_le_todas_as_partes(self):
        banco = banco_da_url("postgresql://ana:s%40nha@db.exemplo.com:6543/site?sslmode=require")
        self.assertEqual(
            (banco["USER"], banco["PASSWORD"], banco["HOST"], banco["PORT"], banco["NAME"]),
            ("ana", "s@nha", "db.exemplo.com", "6543", "site"))
        self.assertEqual(banco["OPTIONS"], {"sslmode": "require"})

    def test_neon_usa_conexao_direta(self):
        banco = banco_da_url("postgresql://a:b@ep-x-1-pooler.us-east-1.aws.neon.tech/neondb")
        self.assertEqual(banco["HOST"], "ep-x-1.us-east-1.aws.neon.tech")

    def test_url_invalida_nao_mostra_a_senha(self):
        with self.assertRaises(ValueError) as contexto:
            banco_da_url("mysql://ana:segredo@host/banco")
        self.assertNotIn("segredo", str(contexto.exception))


class PublicarBancoTests(SimpleTestCase):
    def test_sem_endereco_explica_o_que_fazer(self):
        with mock.patch.dict(os.environ, {"DATABASE_URL_PUBLICACAO": ""}):
            with self.assertRaisesMessage(CommandError, "DATABASE_URL_PUBLICACAO"):
                call_command("publicar_banco")
