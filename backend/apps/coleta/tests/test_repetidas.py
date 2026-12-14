"""Noticias repetidas: series automaticas, mesma manchete e links embrulhados."""
import io
from datetime import timedelta
from email.utils import format_datetime

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from apps.coleta.models import FonteNoticia
from apps.coleta.services import chave_serie, sincronizar_fonte
from apps.coleta.texto import normalizar_url
from apps.news.models import Noticia, StatusNoticia

from .base import BaseColeta, resposta

FOLHA = "https://www1.folha.uol.com.br/poder/2026/12/materia-x.shtml"


def rss(*itens):
    """itens: (titulo, link[, minutos_atras])"""
    agora = timezone.now()
    corpo = "".join(
        f"<item><title>{titulo}</title><link>{link}</link>"
        f"<pubDate>{format_datetime(agora - timedelta(minutes=resto[0] if resto else 0))}</pubDate>"
        f"<description>Resumo de {titulo}</description></item>"
        for titulo, link, *resto in itens
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>F</title>{corpo}</channel></rss>'.encode()


def previsao(cidade, minutos=0):
    return (f"Previsão do tempo hoje para {cidade} (SP): sol com algumas nuvens",
            f"https://g1.test/tempo/{cidade.lower()}", minutos)


class LinkEmbrulhadoTests(SimpleTestCase):
    def test_desembrulha_redirecionamento_da_folha(self):
        for feed in ("poder", "emcimadahora"):
            self.assertEqual(
                normalizar_url(f"https://redir.folha.com.br/redir/online/{feed}/rss091/*{FOLHA}"),
                FOLHA)

    def test_link_comum_nao_muda(self):
        self.assertEqual(normalizar_url("https://a.test/x/*y"), "https://a.test/x/*y")

    def test_chave_serie_ignora_titulo_curto(self):
        self.assertEqual(chave_serie("Lula viaja hoje"), "")
        self.assertEqual(chave_serie(previsao("Osasco")[0]), "previsao do tempo hoje para")


class FiltroDeRepetidasTests(BaseColeta):
    def outra_fonte(self, nome="Outra"):
        return FonteNoticia.objects.create(nome=nome, url_feed=f"https://{nome.lower()}.test/rss",
                                           categoria_padrao=self.brasil)

    def sincronizar(self, fonte, conteudo):
        with self.baixar_retornando(resposta(conteudo)):
            return sincronizar_fonte(fonte)

    def test_serie_automatica_entra_so_a_mais_recente(self):
        execucao = self.sincronizar(self.fonte, rss(
            previsao("Osasco", 3), previsao("Santos", 1), previsao("Campinas", 2),
            ("Congresso aprova a reforma tributaria em segundo turno", "https://g1.test/reforma"),
        ))
        self.assertEqual(execucao.novas, 2)
        self.assertEqual(execucao.ignoradas, 2)
        self.assertTrue(Noticia.objects.filter(titulo__contains="Santos").exists())

        # proxima coleta, outra fonte, mesma serie: ja tem uma nas ultimas 24 h
        execucao = self.sincronizar(self.outra_fonte(), rss(
            previsao("Sorocaba"), previsao("Jundiai"), previsao("Taubate")))
        self.assertEqual(execucao.novas, 0)

    @override_settings(COLETA_MAXIMO_POR_SERIE=0)
    def test_filtro_de_serie_pode_ser_desligado(self):
        execucao = self.sincronizar(self.fonte, rss(
            previsao("Osasco"), previsao("Santos"), previsao("Campinas")))
        self.assertEqual(execucao.novas, 3)

    def test_titulos_parecidos_em_pouca_quantidade_entram(self):
        execucao = self.sincronizar(self.fonte, rss(previsao("Osasco"), previsao("Santos")))
        self.assertEqual(execucao.novas, 2)

    def test_mesma_manchete_de_outra_fonte_e_ignorada(self):
        titulo = "Dolar cai a R$ 5 com otimismo sobre juros nos Estados Unidos"
        self.sincronizar(self.fonte, rss((titulo, "https://a.test/dolar")))
        execucao = self.sincronizar(self.outra_fonte(), rss((titulo, "https://b.test/dolar")))
        self.assertEqual(execucao.novas, 0)
        self.assertEqual(Noticia.objects.filter(titulo=titulo).count(), 1)

    def test_mesmo_link_da_folha_por_dois_feeds_entra_uma_vez(self):
        titulo = "Motta reivindica indicar presidente da Caixa"
        self.sincronizar(self.fonte, rss(
            (titulo, f"https://redir.folha.com.br/redir/online/poder/rss091/*{FOLHA}")))
        self.sincronizar(self.outra_fonte(), rss(
            (titulo + " e repetir acordo",
             f"https://redir.folha.com.br/redir/online/emcimadahora/rss091/*{FOLHA}")))
        self.assertEqual(Noticia.objects.count(), 1)
        self.assertEqual(Noticia.objects.get().url_original, FOLHA)


class LimparRepetidasTests(BaseColeta):
    def importar(self, fonte, *itens):
        with override_settings(COLETA_MAXIMO_POR_SERIE=0), \
                self.baixar_retornando(resposta(rss(*itens))):
            sincronizar_fonte(fonte)

    def test_arquiva_series_e_manchetes_repetidas(self):
        outra = FonteNoticia.objects.create(nome="Outra", url_feed="https://o.test/rss",
                                            categoria_padrao=self.brasil)
        self.importar(self.fonte, previsao("Osasco", 3), previsao("Santos", 1),
                      previsao("Campinas", 2),
                      ("Noticia comum sobre a economia do pais hoje", "https://a.test/eco", 5))
        self.importar(outra, ("Outra noticia comum sobre a economia do pais", "https://b.test/x"))
        # mesma manchete gravada antes da correcao (dado antigo)
        Noticia.objects.filter(url_original="https://b.test/x").update(
            titulo="Noticia comum sobre a economia do pais hoje")

        call_command("coleta_limpar_repetidas", "--simular", stdout=io.StringIO())
        self.assertFalse(Noticia.objects.filter(status=StatusNoticia.ARQUIVADA).exists())

        call_command("coleta_limpar_repetidas", stdout=io.StringIO())
        publicadas = Noticia.objects.filter(status=StatusNoticia.PUBLICADA)
        self.assertEqual(publicadas.count(), 2)
        self.assertTrue(publicadas.filter(titulo__contains="Santos").exists())  # a mais recente
        self.assertTrue(publicadas.filter(url_original="https://a.test/eco").exists())  # a 1a
        self.assertEqual(Noticia.objects.filter(status=StatusNoticia.ARQUIVADA).count(), 3)

    def test_nao_toca_materias_da_redacao(self):
        call_command("coleta_limpar_repetidas", stdout=io.StringIO())  # banco sem importadas
        self.assertFalse(Noticia.objects.filter(status=StatusNoticia.ARQUIVADA).exists())
