from django.db.models import Q
from django_filters import rest_framework as filters

from apps.categories.models import Tag
from apps.coleta.fontes_brasil import FONTES_NORDESTE

from .models import Noticia


class NoticiaFilter(filters.FilterSet):
    categoria = filters.CharFilter(field_name="categoria__slug", lookup_expr="iexact")
    tag = filters.CharFilter(field_name="tags__slug", lookup_expr="iexact")
    autor = filters.CharFilter(field_name="autor__username", lookup_expr="iexact")
    desde = filters.DateTimeFilter(field_name="data_publicacao", lookup_expr="gte")
    ate = filters.DateTimeFilter(field_name="data_publicacao", lookup_expr="lte")
    formato = filters.CharFilter(field_name="formato", lookup_expr="iexact")
    destaque = filters.BooleanFilter(field_name="destaque")
    exclusivo = filters.BooleanFilter(field_name="exclusivo")
    fonte = filters.CharFilter(field_name="fonte_externa__slug", lookup_expr="iexact")
    origem = filters.ChoiceFilter(
        choices=(("importada", "Importada de fonte externa"), ("redacao", "Da redacao")),
        method="filtrar_origem",
    )
    regiao = filters.ChoiceFilter(choices=(("nordeste", "Nordeste"),), method="filtrar_regiao")

    class Meta:
        model = Noticia
        fields = ["categoria", "tag", "autor", "desde", "ate",
                  "formato", "destaque", "exclusivo", "fonte", "origem", "regiao"]

    def filtrar_regiao(self, consulta, nome, valor):
        """Veiculos do Nordeste (menos o noticiario internacional deles) e as materias
        marcadas com a tag "nordeste", para a redacao poder incluir as suas."""
        dos_veiculos = Q(
            fonte_externa__url_feed__in=[fonte[1] for fonte in FONTES_NORDESTE]
        ) & ~Q(categoria__slug="mundo")
        com_tag = Q(pk__in=Tag.objects.filter(slug="nordeste").values("noticias"))
        return consulta.filter(dos_veiculos | com_tag)

    def filtrar_origem(self, consulta, nome, valor):
        externa = Q(fonte_externa__isnull=False) | ~Q(url_original="")
        if valor == "importada":
            return consulta.filter(externa)
        if valor == "redacao":
            return consulta.exclude(externa)
        return consulta
