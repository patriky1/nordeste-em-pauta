"""Apuracao: importacao, API publica, versao (tempo real) e planilha do admin."""
import io
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.apuracao.models import Apuracao, Candidato, Cargo, LocalVotacao, Urna, Voto
from apps.apuracao.planilha import separar_numero
from apps.apuracao.services import montar_tabela

User = get_user_model()


def importar_2022(**opcoes):
    call_command("importar_apuracao", stdout=io.StringIO(), **opcoes)
    return Apuracao.objects.get(slug="apuracao-2022")


class ImportacaoTests(TestCase):
    def test_importa_a_planilha_2022_completa(self):
        apuracao = importar_2022()
        self.assertEqual(apuracao.locais.count(), 7)
        self.assertEqual(Urna.objects.filter(local__apuracao=apuracao).count(), 20)
        cargos = list(apuracao.cargos.values_list("nome", flat=True))
        self.assertEqual(cargos, ["Deputado Federal", "Deputado Estadual", "Senador",
                                  "Governador", "Presidente"])
        self.assertEqual(Candidato.objects.filter(cargo__apuracao=apuracao).count(), 148)

    def test_totais_iguais_aos_da_planilha(self):
        tabela = montar_tabela(importar_2022())
        federal = tabela["cargos"][0]
        wellington = federal["candidatos"][0]
        self.assertEqual((wellington["nome"], wellington["numero"]), ("WELLINGTON ROBERTO", "2222"))
        self.assertEqual(wellington["votos"][:3], [82, 122, 94])
        self.assertEqual(federal["total"], 3807)
        self.assertEqual(tabela["totais"]["urnas"], 20)
        primeira = tabela["urnas"][0]
        self.assertEqual((primeira["secoes"], primeira["aptos"], primeira["faltosos"]), ("41", 192, 21))
        # COMP vazio na planilha: calculado como aptos - faltosos
        self.assertEqual(primeira["comparecimento"], 171)
        self.assertFalse(primeira["comparecimento_informado"])

    def test_celula_vazia_e_diferente_de_zero(self):
        tabela = montar_tabela(importar_2022())
        legal = next(c for c in tabela["cargos"][1]["candidatos"] if c["nome"] == "LEGAL")
        self.assertEqual(legal["votos"][0], 0)
        self.assertIsNone(legal["votos"][3])

    def test_nao_duplica_sem_substituir(self):
        importar_2022()
        with self.assertRaises(CommandError):
            importar_2022()
        importar_2022(substituir=True)
        self.assertEqual(Apuracao.objects.count(), 1)

    def test_importacao_vazia_mantem_estrutura(self):
        apuracao = importar_2022(vazia=True)
        self.assertEqual(Candidato.objects.filter(cargo__apuracao=apuracao).count(), 148)
        self.assertFalse(Voto.objects.exists())

    def test_separa_numero_do_nome(self):
        self.assertEqual(separar_numero("CIDA RAMOS 13400"), ("CIDA RAMOS", "13400"))
        self.assertEqual(separar_numero("FELIPE D1AVILA"), ("FELIPE D1AVILA", ""))
        self.assertEqual(separar_numero("  LULA "), ("LULA", ""))


class ApiTests(TestCase):
    def setUp(self):
        self.apuracao = importar_2022()
        self.url = f"/api/apuracao/{self.apuracao.slug}/"

    def test_lista_e_detalhe_publicos(self):
        lista = self.client.get("/api/apuracao/").json()
        self.assertEqual(lista[0]["slug"], "apuracao-2022")
        dados = self.client.get(self.url).json()
        self.assertTrue(dados["alterado"])
        self.assertEqual(len(dados["cargos"]), 5)

    def test_versao_igual_devolve_resposta_curta(self):
        versao = self.client.get(self.url).json()["versao"]
        curta = self.client.get(self.url, {"versao": versao}).json()
        self.assertEqual(curta, {"alterado": False, "versao": versao})

    def test_qualquer_alteracao_muda_a_versao(self):
        versao = Apuracao.objects.get().versao
        voto = Voto.objects.first()
        voto.quantidade = 999
        voto.save()
        self.assertEqual(Apuracao.objects.get().versao, versao + 1)
        Candidato.objects.first().delete()
        self.assertGreater(Apuracao.objects.get().versao, versao + 1)
        dados = self.client.get(self.url, {"versao": versao}).json()
        self.assertTrue(dados["alterado"])

    def test_oculta_nao_aparece_para_o_publico(self):
        Apuracao.objects.update(publicada=False)
        self.assertEqual(self.client.get("/api/apuracao/").json(), [])
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_api_publica_e_somente_leitura(self):
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)


SEM_MANIFEST = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=SEM_MANIFEST)  # paginas do admin sem precisar de collectstatic
class PlanilhaAdminTests(TestCase):
    def setUp(self):
        self.apuracao = importar_2022()
        self.admin = User.objects.create_superuser(
            username="chefe", email="chefe@teste.com", password="SenhaForte123!")
        self.client.force_login(self.admin)
        pk = self.apuracao.pk
        self.url_planilha = reverse("admin:apuracao_planilha", args=[pk])
        self.url_dados = reverse("admin:apuracao_planilha_dados", args=[pk])
        self.url_salvar = reverse("admin:apuracao_planilha_salvar", args=[pk])
        self.url_adicionar = reverse("admin:apuracao_planilha_adicionar", args=[pk])
        self.url_remover = reverse("admin:apuracao_planilha_remover", args=[pk])
        self.candidato = Candidato.objects.filter(cargo__apuracao=self.apuracao).first()
        self.urna = Urna.objects.filter(local__apuracao=self.apuracao).first()

    def post(self, url, dados):
        return self.client.post(url, json.dumps(dados), content_type="application/json")

    def test_paginas_do_admin_abrem(self):
        for url in (self.url_planilha, self.url_dados,
                    reverse("admin:apuracao_apuracao_changelist"),
                    reverse("admin:apuracao_apuracao_change", args=[self.apuracao.pk]),
                    reverse("admin:apuracao_localvotacao_changelist"),
                    reverse("admin:apuracao_cargo_change",
                            args=[self.apuracao.cargos.first().pk]),
                    reverse("admin:apuracao_candidato_changelist")):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_salva_voto_e_reflete_na_api(self):
        resposta = self.post(self.url_salvar, {
            "tipo": "voto", "candidato": self.candidato.pk, "urna": self.urna.pk, "valor": "1.234"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["valor"], 1234)
        dados = self.client.get(f"/api/apuracao/{self.apuracao.slug}/").json()
        self.assertEqual(dados["cargos"][0]["candidatos"][0]["votos"][0], 1234)

    def test_celula_vazia_grava_nulo(self):
        self.post(self.url_salvar, {"tipo": "voto", "candidato": self.candidato.pk,
                                    "urna": self.urna.pk, "valor": ""})
        self.assertIsNone(Voto.objects.get(candidato=self.candidato, urna=self.urna).quantidade)

    def test_rejeita_valor_invalido(self):
        for valor in ("-3", "abc", "1,5", "99999999"):
            resposta = self.post(self.url_salvar, {
                "tipo": "voto", "candidato": self.candidato.pk, "urna": self.urna.pk,
                "valor": valor})
            self.assertEqual(resposta.status_code, 400, valor)
            self.assertIn("erro", resposta.json())

    def test_edita_urna_candidato_local_e_cargo(self):
        local = self.apuracao.locais.first()
        cargo = self.apuracao.cargos.first()
        edicoes = [
            {"tipo": "urna", "id": self.urna.pk, "campo": "comparecimento", "valor": "170"},
            {"tipo": "urna", "id": self.urna.pk, "campo": "secoes", "valor": "41/99"},
            {"tipo": "candidato", "id": self.candidato.pk, "campo": "nome", "valor": "Novo Nome"},
            {"tipo": "candidato", "id": self.candidato.pk, "campo": "numero", "valor": "1234"},
            {"tipo": "local", "id": local.pk, "campo": "nome", "valor": "Escola Nova"},
            {"tipo": "cargo", "id": cargo.pk, "campo": "nome", "valor": "Dep. Federal"},
        ]
        for edicao in edicoes:
            self.assertEqual(self.post(self.url_salvar, edicao).status_code, 200, edicao)
        self.urna.refresh_from_db()
        self.candidato.refresh_from_db()
        self.assertEqual((self.urna.comparecimento, self.urna.secoes), (170, "41/99"))
        self.assertEqual((self.candidato.nome, self.candidato.numero), ("Novo Nome", "1234"))
        self.assertEqual(LocalVotacao.objects.get(pk=local.pk).nome, "Escola Nova")
        self.assertEqual(Cargo.objects.get(pk=cargo.pk).nome, "Dep. Federal")

    def test_nome_vazio_e_campo_desconhecido_sao_recusados(self):
        self.assertEqual(self.post(self.url_salvar, {
            "tipo": "candidato", "id": self.candidato.pk, "campo": "nome", "valor": " "}
        ).status_code, 400)
        self.assertEqual(self.post(self.url_salvar, {
            "tipo": "candidato", "id": self.candidato.pk, "campo": "cargo_id", "valor": "1"}
        ).status_code, 400)

    def test_nao_edita_celula_de_outra_apuracao(self):
        outra = Apuracao.objects.create(titulo="Outra", ano=2024)
        url = reverse("admin:apuracao_planilha_salvar", args=[outra.pk])
        resposta = self.post(url, {"tipo": "voto", "candidato": self.candidato.pk,
                                   "urna": self.urna.pk, "valor": "5"})
        self.assertEqual(resposta.status_code, 400)

    def test_adiciona_e_remove_candidato_e_urna(self):
        cargo = self.apuracao.cargos.first()
        novo = self.post(self.url_adicionar, {"tipo": "candidato", "cargo": cargo.pk,
                                              "nome": "Fulano", "numero": "77"}).json()
        self.assertTrue(Candidato.objects.filter(pk=novo["id"], nome="Fulano").exists())
        urna = self.post(self.url_adicionar, {"tipo": "urna", "local": self.urna.local_id,
                                              "secoes": "300"}).json()
        self.assertTrue(Urna.objects.filter(pk=urna["id"], secoes="300").exists())
        self.post(self.url_remover, {"tipo": "candidato", "id": novo["id"]})
        self.assertFalse(Candidato.objects.filter(pk=novo["id"]).exists())
        tabela = self.client.get(self.url_dados).json()
        self.assertEqual(len(tabela["urnas"]), 21)

    def test_dados_do_admin_respeitam_versao(self):
        versao = self.client.get(self.url_dados).json()["versao"]
        self.assertFalse(self.client.get(self.url_dados, {"versao": versao}).json()["alterado"])

    def test_usuario_so_com_visualizacao_nao_salva(self):
        leitor = User.objects.create_user(username="leitor", email="l@t.com",
                                          password="SenhaForte123!", is_staff=True)
        leitor.user_permissions.add(Permission.objects.get(codename="view_apuracao"))
        self.client.force_login(leitor)
        self.assertEqual(self.client.get(self.url_planilha).status_code, 200)
        resposta = self.post(self.url_salvar, {"tipo": "voto", "candidato": self.candidato.pk,
                                               "urna": self.urna.pk, "valor": "5"})
        self.assertEqual(resposta.status_code, 403)

    def test_anonimo_e_redirecionado_para_o_login(self):
        antes = Voto.objects.get(candidato=self.candidato, urna=self.urna).quantidade
        self.client.logout()
        self.assertEqual(self.client.get(self.url_planilha).status_code, 302)
        resposta = self.post(self.url_salvar, {"tipo": "voto", "candidato": self.candidato.pk,
                                               "urna": self.urna.pk, "valor": "5"})
        self.assertEqual(resposta.status_code, 302)
        depois = Voto.objects.get(candidato=self.candidato, urna=self.urna).quantidade
        self.assertEqual(antes, depois)

    def test_exige_csrf(self):
        from django.test import Client

        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.admin)
        resposta = cliente.post(self.url_salvar, json.dumps({
            "tipo": "voto", "candidato": self.candidato.pk, "urna": self.urna.pk, "valor": "5"}),
            content_type="application/json")
        self.assertEqual(resposta.status_code, 403)
