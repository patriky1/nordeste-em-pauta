"""Arquiva as noticias IMPORTADAS que repetem outra ja publicada.

    python manage.py coleta_limpar_repetidas --simular   # so mostra o que faria
    python manage.py coleta_limpar_repetidas             # arquiva

Tres casos (em todos fica a primeira publicada, ou a mais recente no caso das series):
- mesmo link real (ex.: a Folha manda a mesma materia por dois feeds, cada um com um
  redirecionamento diferente na frente do link);
- mesma manchete vinda de outra fonte;
- serie gerada por modelo ("Previsao do tempo hoje para <cidade>..."): fica
  COLETA_MAXIMO_POR_SERIE por dia.

Nada e apagado: as noticias vao para "Arquivada" e podem voltar pelo painel. As materias
da redacao (sem fonte externa) nunca sao tocadas. A coleta ja evita esses casos daqui
para frente; este comando arruma o que entrou antes.
"""
from collections import Counter, defaultdict

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.coleta.services import SERIE_MINIMO, chave_serie
from apps.coleta.texto import normalizar_texto, normalizar_url
from apps.news.models import Noticia, StatusNoticia


class Command(BaseCommand):
    help = "Arquiva noticias importadas repetidas (mesmo link, mesma manchete ou serie automatica)."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true",
                            help="Mostra o que seria arquivado, sem gravar nada.")

    def handle(self, *args, **opcoes):
        noticias = list(
            Noticia.objects.select_related(None).prefetch_related(None)
            .filter(fonte_externa__isnull=False, status=StatusNoticia.PUBLICADA)
            .exclude(data_publicacao__isnull=True)
            .order_by("data_publicacao", "id")
            .only("id", "titulo", "url_original", "data_publicacao", "fonte_externa_id")
        )
        arquivar = {}        # id -> motivo
        corrigir_url = {}    # id -> link real (para as que ficam)

        # 1 e 2) mesmo link real ou mesma manchete: fica a primeira
        por_url, por_titulo = {}, {}
        for noticia in noticias:
            url = normalizar_url(noticia.url_original)
            titulo = normalizar_texto(noticia.titulo)
            if (url and url in por_url) or titulo in por_titulo:
                arquivar[noticia.id] = "mesma materia"
                continue
            if url:
                por_url[url] = noticia.id
                if url != noticia.url_original:
                    corrigir_url[noticia.id] = url
            por_titulo[titulo] = noticia.id

        # 3) series automaticas: por dia, ficam as COLETA_MAXIMO_POR_SERIE mais recentes
        limite = int(getattr(settings, "COLETA_MAXIMO_POR_SERIE", 1))
        if limite > 0:
            grupos = defaultdict(list)
            for noticia in noticias:
                chave = chave_serie(noticia.titulo)
                if chave and noticia.id not in arquivar:
                    dia = timezone.localdate(noticia.data_publicacao)
                    grupos[(chave, dia)].append(noticia)
            for itens in grupos.values():
                maior_lote = max(Counter(n.fonte_externa_id for n in itens).values())
                if maior_lote < SERIE_MINIMO:  # nao e serie de modelo, so assunto parecido
                    continue
                itens.sort(key=lambda n: (n.data_publicacao, n.id), reverse=True)
                for noticia in itens[limite:]:
                    arquivar[noticia.id] = "serie automatica"

        # nao reescreve link de quem vai ser arquivada, nem cria conflito com outro registro
        corrigir_url = {i: u for i, u in corrigir_url.items() if i not in arquivar}
        ocupadas = set(Noticia.objects.filter(url_original__in=corrigir_url.values())
                       .values_list("url_original", flat=True))
        corrigir_url = {i: u for i, u in corrigir_url.items() if u not in ocupadas}

        titulos = {n.id: n.titulo for n in noticias}
        motivos = Counter(arquivar.values())
        self.stdout.write(f"{len(noticias)} noticia(s) importada(s) publicada(s) analisada(s).")
        for motivo, total in motivos.most_common():
            self.stdout.write(f"  {total} a arquivar: {motivo}")
        exemplos = Counter(" ".join(titulos[i].split()[:5]) for i in arquivar)
        for inicio, total in exemplos.most_common(8):
            self.stdout.write(f"    {total:3d}x  {inicio}...")
        self.stdout.write(f"  {len(corrigir_url)} link(s) de redirecionamento trocado(s) pelo link real.")

        if opcoes["simular"]:
            self.stdout.write(self.style.WARNING("Simulacao: nada foi gravado."))
            return
        with transaction.atomic():
            Noticia.objects.filter(id__in=list(arquivar)).update(
                status=StatusNoticia.ARQUIVADA, atualizado_em=timezone.now())
            for noticia_id, url in corrigir_url.items():
                Noticia.objects.filter(id=noticia_id).update(url_original=url)
        if arquivar:
            from apps.news.services import invalidar_carrossel

            invalidar_carrossel()
        self.stdout.write(self.style.SUCCESS(
            f"{len(arquivar)} noticia(s) arquivada(s). Para desfazer, mude o status no painel."))
