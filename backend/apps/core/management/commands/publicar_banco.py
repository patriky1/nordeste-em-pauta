"""Copia o banco local para o banco da versao online (PostgreSQL vazio).

    1. em backend/.env:  DATABASE_URL_PUBLICACAO=postgresql://usuario:senha@host/banco
    2. python manage.py publicar_banco

O banco local so e lido. No destino:
- as contas de demonstracao (senha publica no codigo) entram desativadas e sem senha;
- videos e coberturas ao vivo de demonstracao ficam de fora;
- sessoes e historico do django-admin nao sao copiados.

Tudo acontece numa transacao: se algo falhar, o destino continua sem dados.
"""
import os
from contextlib import contextmanager

from django.apps import apps
from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import OperationalError, connections, transaction

from apps.coleta.trava import trava_coleta
from config.banco import banco_da_url

DESTINO = "publicacao"
LOTE = 500
SENHA_DEMO = "pauta12345"                         # a do seed_data
VIDEO_DEMO = "picsum.photos/seed/video"
COBERTURA_DEMO = "Cobertura ao vivo: votacao do novo marco regulatorio"
# recriados pelo migrate (ids proprios de cada banco) ou sem utilidade no destino
IGNORADOS = {"contenttypes.contenttype", "auth.permission", "sessions.session", "admin.logentry"}


@contextmanager
def datas_originais(modelos):
    """Desliga auto_now/auto_now_add para o bulk_create nao trocar as datas por 'agora'."""
    alterados = []
    for modelo in modelos:
        for campo in modelo._meta.local_fields:
            for opcao in ("auto_now", "auto_now_add"):
                if getattr(campo, opcao, False):
                    setattr(campo, opcao, False)
                    alterados.append((campo, opcao))
    try:
        yield
    finally:
        for campo, opcao in alterados:
            setattr(campo, opcao, True)


class Command(BaseCommand):
    help = "Copia o banco local para o banco da versao online (DATABASE_URL_PUBLICACAO)."

    def handle(self, *args, **opcoes):
        url = os.environ.get("DATABASE_URL_PUBLICACAO", "")
        if not url:
            raise CommandError("Defina DATABASE_URL_PUBLICACAO em backend/.env.")
        try:
            banco = banco_da_url(url)
        except ValueError as erro:
            raise CommandError(str(erro)) from None

        connections.databases[DESTINO] = connections.configure_settings(
            {"default": {}, DESTINO: banco})[DESTINO]
        User = apps.get_model("users.User")

        self.stdout.write(f"Preparando as tabelas em {banco['HOST']}...")
        try:
            call_command("migrate", database=DESTINO, interactive=False, verbosity=0)
        except OperationalError as erro:
            raise CommandError(f"Nao foi possivel conectar ao banco online: {erro}") from None
        if User.objects.using(DESTINO).exists():
            raise CommandError("O banco online ja tem dados; nada foi copiado. "
                               "Para recomecar, crie um banco vazio no painel do provedor.")

        modelos = [m for m in apps.get_models(include_auto_created=True)
                   if m._meta.managed and not m._meta.proxy
                   and m._meta.label_lower not in IGNORADOS
                   and not any(f.related_model and f.related_model._meta.label_lower == "auth.permission"
                               for f in m._meta.local_fields)]

        with trava_coleta() as obtida:
            if not obtida:
                raise CommandError("Ha uma coleta em andamento. Espere terminar e tente de novo.")
            with datas_originais(modelos), transaction.atomic(using=DESTINO):
                for modelo in modelos:
                    self._copiar(modelo)
                with connections[DESTINO].cursor() as cursor:
                    for sql in connections[DESTINO].ops.sequence_reset_sql(no_style(), modelos):
                        cursor.execute(sql)

        self.stdout.write(self.style.SUCCESS("Pronto: banco online preenchido."))
        admins = User.objects.using(DESTINO).filter(is_superuser=True, is_active=True)
        self.stdout.write("Administradores ativos: " + (
            ", ".join(admins.values_list("username", flat=True))
            or "NENHUM (crie um com createsuperuser)"))

    def _copiar(self, modelo):
        rotulo = modelo._meta.label_lower
        consulta = modelo._base_manager.using("default").order_by("pk")
        if rotulo == "news.video":
            consulta = consulta.exclude(thumbnail_url__contains=VIDEO_DEMO)
        elif rotulo == "news.coberturaaovivo":
            consulta = consulta.exclude(titulo=COBERTURA_DEMO)
        elif rotulo == "news.atualizacaoaovivo":
            consulta = consulta.exclude(cobertura__titulo=COBERTURA_DEMO)

        total, desativadas, lote = 0, [], []

        def gravar():
            # _state.db aponta para o banco local; o bulk_create(using) grava no destino
            modelo._base_manager.using(DESTINO).bulk_create(lote, batch_size=LOTE)
            lote.clear()

        for objeto in consulta.iterator(chunk_size=LOTE):
            if rotulo == "users.user" and objeto.check_password(SENHA_DEMO):
                objeto.is_active = objeto.is_staff = objeto.is_superuser = False
                objeto.password = make_password(None)
                desativadas.append(objeto.username)
            lote.append(objeto)
            total += 1
            if len(lote) >= LOTE:
                gravar()
        if lote:
            gravar()
        if total:
            self.stdout.write(f"  {modelo._meta.label}: {total}")
        if desativadas:
            self.stdout.write(f"    contas de demonstracao desativadas: {', '.join(desativadas)}")
