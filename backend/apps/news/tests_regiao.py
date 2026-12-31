from django.utils import timezone
from rest_framework.test import APITestCase

from apps.categories.models import Categoria, Tag
from apps.coleta.fontes_brasil import FONTES_NORDESTE
from apps.coleta.models import FonteNoticia
from apps.users.models import User

from .models import Noticia, StatusNoticia


class RegiaoNordesteTests(APITestCase):
    def setUp(self):
        self.autor = User.objects.create_user(
            username="repo", email="repo@teste.com", password="senhaforte123")
        self.cidades = Categoria.objects.create(nome="Cidades", slug="cidades")
        self.mundo = Categoria.objects.create(nome="Mundo", slug="mundo")
        nome, url, site, _ = FONTES_NORDESTE[0]
        self.regional = FonteNoticia.objects.create(
            nome=nome, url_feed=url, url_site=site, categoria_padrao=self.cidades)
        self.nacional = FonteNoticia.objects.create(
            nome="Nacional", url_feed="https://exemplo.test/rss", categoria_padrao=self.cidades)

    def noticia(self, titulo, fonte=None, categoria=None):
        return Noticia.objects.create(
            titulo=titulo, conteudo="texto", autor=self.autor,
            categoria=categoria or self.cidades, fonte_externa=fonte,
            status=StatusNoticia.PUBLICADA, data_publicacao=timezone.now())

    def test_filtra_noticias_da_regiao(self):
        self.noticia("regional", self.regional)
        self.noticia("regional mundo", self.regional, self.mundo)
        self.noticia("nacional", self.nacional)
        self.noticia("redacao sem tag")
        tags = [Tag.objects.create(nome="Nordeste", slug="nordeste"),
                Tag.objects.create(nome="Praia", slug="praia")]
        self.noticia("redacao com tag").tags.set(tags)

        dados = self.client.get("/api/news/?regiao=nordeste").data
        self.assertEqual(dados["count"], 2)
        self.assertEqual({n["titulo"] for n in dados["results"]},
                         {"regional", "redacao com tag"})
        self.assertEqual(self.client.get("/api/news/").data["count"], 5)
