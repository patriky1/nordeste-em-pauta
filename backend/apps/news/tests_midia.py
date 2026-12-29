"""Envio de imagens pelo painel com os arquivos guardados no banco (apps/news/midia.py)."""
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import path
from rest_framework import status
from rest_framework.test import APITestCase

from apps.users.models import User
from config.urls import urlpatterns as rotas

from .midia import LIMITE_BYTES, servir_midia
from .models import ArquivoEnviado

# este arquivo tambem serve de ROOT_URLCONF: as rotas do projeto + /media/
urlpatterns = [path("media/<path:nome>", servir_midia), *rotas]

GIF = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00"
       b"\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;")


@override_settings(
    ROOT_URLCONF="apps.news.tests_midia",
    STORAGES={**settings.STORAGES,
              "default": {"BACKEND": "apps.news.midia.ArmazenamentoNoBanco"},
              "staticfiles": {
                  "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class MidiaNoBancoTests(APITestCase):
    """Na Vercel nao ha disco: o banner enviado pelo painel precisa ir para o banco."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="chefe", email="chefe@teste.com", password="senhaforte123")
        self.client.force_login(self.admin)

    def enviar(self, nome="banner.gif", conteudo=GIF, tipo="image/gif"):
        return self.client.post("/django-admin/news/anuncio/add/", {
            "titulo": "Loja", "posicao": "TOPO", "url_destino": "https://loja.test",
            "ativo": "on", "inicio_0": "01/01/2026", "inicio_1": "00:00:00",
            "impressoes": 0, "cliques": 0,
            "imagem": SimpleUploadedFile(nome, conteudo, tipo)})

    def test_gif_enviado_no_painel_aparece_no_site(self):
        self.assertEqual(self.enviar().status_code, status.HTTP_302_FOUND)
        self.client.logout()
        anuncio = self.client.get("/api/ads/?posicao=TOPO").json()["results"][0]
        self.assertIn("/media/anuncios/banner-", anuncio["imagem_final"])
        imagem = self.client.get(anuncio["imagem_final"])
        self.assertEqual(imagem.status_code, status.HTTP_200_OK)
        self.assertEqual(imagem.content, GIF)
        self.assertEqual(imagem["Content-Type"], "image/gif")
        self.assertIn("s-maxage", imagem["Cache-Control"])

    def test_mesmo_nome_nao_sobrescreve(self):
        self.enviar()
        self.enviar()
        self.assertEqual(ArquivoEnviado.objects.count(), 2)

    def test_imagem_grande_mostra_aviso_em_vez_de_erro(self):
        resposta = self.enviar(conteudo=GIF + b"\x00" * LIMITE_BYTES)
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertContains(resposta, "no maximo 4 MB")
        self.assertFalse(ArquivoEnviado.objects.exists())

    def test_arquivo_que_nao_e_imagem_vira_anexo(self):
        nome = default_storage.save("midias/pagina.html", ContentFile(b"<script>1</script>"))
        resposta = self.client.get(default_storage.url(nome))
        self.assertEqual(resposta["Content-Type"], "application/octet-stream")
        self.assertEqual(resposta["Content-Disposition"], "attachment")

    def test_arquivo_inexistente(self):
        self.assertEqual(self.client.get("/media/nada.png").status_code,
                         status.HTTP_404_NOT_FOUND)
