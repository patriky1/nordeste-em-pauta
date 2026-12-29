"""Apaga as noticias IMPORTADAS antigas, para o banco gratuito nao encher.

    python manage.py coleta_limpar_antigas --simular    # so conta
    python manage.py coleta_limpar_antigas              # apaga as com mais de 30 dias
    python manage.py coleta_limpar_antigas --dias 60

A exclusao e definitiva. Ficam sempre: as materias da redacao (sem fonte externa nem
URL original) e as que tem comentario ou favorito.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.comments.models import Comentario
from apps.interactions.models import Favorito
from apps.news.models import Noticia

# a coleta aceita materias de ate COLETA_IDADE_MAXIMA_DIAS (7): apagar mais novas que isso
# faria a proxima coleta trazer tudo de volta
MINIMO_DIAS = 15


class Command(BaseCommand):
    help = "Apaga noticias importadas antigas, sem comentario nem favorito."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=30,
                            help="Apaga as publicadas ha mais que isso (padrao: 30).")
        parser.add_argument("--simular", action="store_true", help="So conta, sem apagar.")

    def handle(self, *args, **opcoes):
        dias = opcoes["dias"]
        if dias < MINIMO_DIAS:
            raise CommandError(f"Use pelo menos {MINIMO_DIAS} dias.")
        antigas = Noticia.objects.filter(
            Q(fonte_externa__isnull=False) | ~Q(url_original=""),
            ~Exists(Comentario.objects.filter(noticia=OuterRef("pk"))),
            ~Exists(Favorito.objects.filter(noticia=OuterRef("pk"))),
            data_publicacao__lt=timezone.now() - timedelta(days=dias),
        )
        total = antigas.count()
        if not opcoes["simular"]:
            antigas.delete()
        acao = "seriam apagadas" if opcoes["simular"] else "apagadas"
        self.stdout.write(f"{total} noticias importadas com mais de {dias} dias {acao}.")
