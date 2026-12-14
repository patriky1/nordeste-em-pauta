"""Coleta automatica dentro do runserver (apps/coleta/agendador_embutido.py)."""
from datetime import timedelta
from unittest import mock

from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from apps.coleta import agendador_embutido as embutido
from apps.coleta.models import ExecucaoColeta, FonteNoticia
from apps.news.models import Noticia

from . import amostras
from .base import BaseColeta, resposta


class DeveIniciarTests(SimpleTestCase):
    def test_runserver_com_autoreload_so_no_processo_do_servidor(self):
        argv = ["manage.py", "runserver"]
        self.assertFalse(embutido.deve_iniciar(argv, {}))  # vigia do autoreload
        self.assertTrue(embutido.deve_iniciar(argv, {"RUN_MAIN": "true"}))

    def test_runserver_noreload(self):
        self.assertTrue(embutido.deve_iniciar(["manage.py", "runserver", "--noreload"], {}))

    def test_outros_comandos_nao_iniciam(self):
        for comando in ("test", "migrate", "shell", "coletar_noticias", "rodar_agendador"):
            self.assertFalse(embutido.deve_iniciar(["manage.py", comando], {"RUN_MAIN": "true"}))
        self.assertFalse(embutido.deve_iniciar(["gunicorn"], {}))

    @override_settings(COLETA_AGENDADOR_EMBUTIDO=False)
    def test_pode_ser_desligado(self):
        self.assertFalse(embutido.deve_iniciar(["manage.py", "runserver", "--noreload"], {}))


class SegundosAteProximaTests(BaseColeta):
    def execucao(self, fonte, minutos_atras):
        execucao = ExecucaoColeta.objects.create(fonte=fonte)
        ExecucaoColeta.objects.filter(pk=execucao.pk).update(
            iniciada_em=timezone.now() - timedelta(minutes=minutos_atras))

    def test_fonte_nunca_coletada_coleta_agora(self):
        self.assertEqual(embutido.segundos_ate_proxima(), 0)

    def test_coleta_recente_espera_o_restante_do_intervalo(self):
        self.execucao(self.fonte, 10)
        faltam = embutido.segundos_ate_proxima()
        self.assertGreater(faltam, 29 * 60)
        self.assertLessEqual(faltam, 30 * 60)

    def test_coleta_vencida_coleta_agora(self):
        self.execucao(self.fonte, 41)
        self.assertEqual(embutido.segundos_ate_proxima(), 0)

    def test_fonte_nova_entre_fontes_em_dia_coleta_agora(self):
        self.execucao(self.fonte, 1)
        FonteNoticia.objects.create(nome="Nova", url_feed="https://nova.test/rss.xml",
                                    categoria_padrao=self.brasil)
        self.assertEqual(embutido.segundos_ate_proxima(), 0)

    def test_sem_fonte_ativa(self):
        FonteNoticia.objects.update(ativa=False)
        self.assertIsNone(embutido.segundos_ate_proxima())


class RodadaTests(BaseColeta):
    def test_coleta_quando_vencida_e_nao_repete_logo_depois(self):
        with self.baixar_retornando(resposta(amostras.RSS)) as baixar:
            self.assertEqual(embutido.rodada(), embutido.VERIFICAR_A_CADA)
            espera = embutido.rodada()  # ja coletou: so espera
        self.assertEqual(baixar.call_count, 1)
        self.assertEqual(Noticia.objects.count(), 3)
        self.assertLessEqual(espera, embutido.VERIFICAR_A_CADA)

    def test_erro_nao_derruba_o_laco(self):
        with mock.patch("apps.coleta.services.sincronizar_todas", side_effect=RuntimeError("x")):
            self.assertEqual(embutido.rodada(), embutido.VERIFICAR_A_CADA)
