import io
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.comments.models import Comentario
from apps.interactions.models import Favorito
from apps.news.models import Noticia, StatusNoticia
from apps.users.models import User

from .base import BaseColeta


class LimparAntigasTests(BaseColeta):
    def setUp(self):
        super().setUp()
        self.usuario = User.objects.create_user(
            username="leitor", email="leitor@teste.com", password="senhaforte123")

    def noticia(self, nome, dias, importada=True):
        return Noticia.objects.create(
            titulo=nome, conteudo="texto", autor=self.usuario, categoria=self.brasil,
            status=StatusNoticia.PUBLICADA,
            data_publicacao=timezone.now() - timedelta(days=dias),
            fonte_externa=self.fonte if importada else None,
            url_original=f"https://exemplo.test/{nome}" if importada else "")

    def limpar(self, *args):
        saida = io.StringIO()
        call_command("coleta_limpar_antigas", *args, stdout=saida)
        return saida.getvalue()

    def restantes(self):
        return set(Noticia.objects.values_list("titulo", flat=True))

    def test_apaga_so_importadas_antigas_sem_interacao(self):
        self.noticia("antiga", 21)
        self.noticia("recente", 19)
        self.noticia("redacao", 300, importada=False)
        Comentario.objects.create(noticia=self.noticia("comentada", 90), autor=self.usuario,
                                  conteudo="oi")
        Favorito.objects.create(noticia=self.noticia("favorita", 90), usuario=self.usuario)
        # a fonte pode ter sido excluida: a materia continua sendo importada
        orfa = self.noticia("orfa", 90)
        Noticia.objects.filter(pk=orfa.pk).update(fonte_externa=None)

        self.assertIn("2 noticias", self.limpar("--simular"))
        self.assertEqual(Noticia.objects.count(), 6)

        self.assertIn("2 noticias", self.limpar())
        self.assertEqual(self.restantes(), {"recente", "redacao", "comentada", "favorita"})
        self.assertIn("0 noticias", self.limpar())

    def test_recusa_prazo_curto(self):
        with self.assertRaises(CommandError):
            self.limpar("--dias", "7")
