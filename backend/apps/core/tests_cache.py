from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.categories.models import Categoria
from apps.news.models import Noticia, StatusNoticia
from apps.users.models import User

CABECALHO = "Vercel-CDN-Cache-Control"


class CacheListasPublicasTests(APITestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(
            username="leitor", email="leitor@teste.com", password="senhaforte123")
        self.noticia = Noticia.objects.create(
            titulo="Publicada", conteudo="texto", autor=self.usuario,
            categoria=Categoria.objects.create(nome="Cidades", slug="cidades"),
            status=StatusNoticia.PUBLICADA, data_publicacao=timezone.now())

    def test_listas_publicas_sao_guardadas(self):
        for caminho in ("news/", "news/?regiao=nordeste", "news/latest/", "news/most-read/",
                        "news/breaking/", "news/destaques/", "news/carrossel/",
                        "news/trending/", "news/for-you/", "categories/",
                        "categories/cidades/", "tags/", "ads/", "analytics/trending/"):
            with self.subTest(caminho):
                resposta = self.client.get(f"/api/{caminho}", HTTP_ORIGIN="http://localhost:5173")
                self.assertEqual(resposta.status_code, 200)
                self.assertIn("max-age=600", resposta[CABECALHO])
                self.assertNotIn("cookie", resposta["Vary"].lower())
                self.assertIn("origin", resposta["Vary"].lower())
                self.assertIn("authorization", resposta["Vary"].lower())

    def test_o_resto_nunca_e_guardado(self):
        for caminho in (f"news/{self.noticia.slug}/", "news/seguindo/", "search/?q=publicada",
                        "comments/?noticia=1", "live/", "auth/me/", "notifications/",
                        "admin/news/", "apuracao/", "categories/nao-existe/"):
            with self.subTest(caminho):
                self.assertNotIn(CABECALHO, self.client.get(f"/api/{caminho}"))

    def test_logado_nunca_e_guardado(self):
        acesso = self.client.post(
            "/api/auth/login/", {"username": "leitor", "email": "leitor@teste.com",
                                 "password": "senhaforte123"}).data["access"]
        resposta = self.client.get("/api/news/for-you/", HTTP_AUTHORIZATION=f"Bearer {acesso}")
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn(CABECALHO, resposta)

    @override_settings(API_CACHE_SEGUNDOS=0)
    def test_da_para_desligar(self):
        self.assertNotIn(CABECALHO, self.client.get("/api/news/"))
