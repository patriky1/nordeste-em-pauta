"""Admin da apuracao: cadastros normais + a tela "Planilha" (edicao celula a celula).

A planilha fica em /django-admin/apuracao/apuracao/<id>/planilha/. Cada celula e salva
sozinha ao sair dela (ou Enter), e a tela se atualiza com o que outras pessoas digitam.
"""
import json

from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Apuracao, Candidato, Cargo, LocalVotacao, Urna
from .services import adicionar_candidato, adicionar_urna, montar_tabela, salvar_celula


class LocalInline(admin.TabularInline):
    model = LocalVotacao
    extra = 0
    fields = ("nome", "ordem")
    show_change_link = True


class CargoInline(admin.TabularInline):
    model = Cargo
    extra = 0
    fields = ("nome", "ordem")
    show_change_link = True


@admin.register(Apuracao)
class ApuracaoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "ano", "publicada", "atualizado_em", "abrir_planilha")
    list_filter = ("publicada", "ano")
    search_fields = ("titulo",)
    readonly_fields = ("abrir_planilha", "versao", "atualizado_em")
    fields = ("titulo", "slug", "ano", "publicada", "observacao", "abrir_planilha",
              "versao", "atualizado_em")
    inlines = [LocalInline, CargoInline]

    @admin.display(description="planilha")
    def abrir_planilha(self, obj):
        if not obj or not obj.pk:
            return "Salve primeiro para abrir a planilha."
        url = reverse("admin:apuracao_planilha", args=[obj.pk])
        return format_html('<a class="button" href="{}">Abrir planilha</a>', url)

    # ------------------------------------------------------------ rotas da planilha
    def get_urls(self):
        envolver = self.admin_site.admin_view
        return [
            path("<int:pk>/planilha/", envolver(self.planilha_view),
                 name="apuracao_planilha"),
            path("<int:pk>/planilha/dados/", envolver(self.dados_view),
                 name="apuracao_planilha_dados"),
            path("<int:pk>/planilha/salvar/", envolver(self.salvar_view),
                 name="apuracao_planilha_salvar"),
            path("<int:pk>/planilha/adicionar/", envolver(self.adicionar_view),
                 name="apuracao_planilha_adicionar"),
            path("<int:pk>/planilha/remover/", envolver(self.remover_view),
                 name="apuracao_planilha_remover"),
        ] + super().get_urls()

    def _apuracao(self, request, pk, editar=False):
        apuracao = get_object_or_404(Apuracao, pk=pk)
        permitido = (self.has_change_permission(request, apuracao) if editar
                     else self.has_view_permission(request, apuracao))
        return apuracao if permitido else None

    @staticmethod
    def _negado():
        return JsonResponse({"erro": "Sem permissao para editar esta apuracao."}, status=403)

    @staticmethod
    def _corpo(request):
        try:
            return json.loads(request.body or b"{}")
        except ValueError:
            return {}

    def planilha_view(self, request, pk):
        apuracao = self._apuracao(request, pk)
        if apuracao is None:
            raise PermissionDenied
        contexto = {
            **self.admin_site.each_context(request),
            "title": f"Planilha: {apuracao.titulo}",
            "apuracao": apuracao,
            "opts": self.model._meta,
            "pode_editar": self.has_change_permission(request, apuracao),
            "urls": {
                "dados": reverse("admin:apuracao_planilha_dados", args=[pk]),
                "salvar": reverse("admin:apuracao_planilha_salvar", args=[pk]),
                "adicionar": reverse("admin:apuracao_planilha_adicionar", args=[pk]),
                "remover": reverse("admin:apuracao_planilha_remover", args=[pk]),
                "editar": reverse("admin:apuracao_apuracao_change", args=[pk]),
                "locais": reverse("admin:apuracao_localvotacao_changelist")
                + f"?apuracao__id__exact={pk}",
                "cargos": reverse("admin:apuracao_cargo_changelist")
                + f"?apuracao__id__exact={pk}",
                "site": f"/apuracao/{apuracao.slug}",
            },
        }
        return TemplateResponse(request, "admin/apuracao/planilha.html", contexto)

    def dados_view(self, request, pk):
        if request.method != "GET":
            return JsonResponse({"erro": "Use GET."}, status=405)
        apuracao = self._apuracao(request, pk)
        if apuracao is None:
            return self._negado()
        versao = request.GET.get("versao", "")
        if versao.isdigit() and int(versao) == apuracao.versao:
            return JsonResponse({"alterado": False, "versao": apuracao.versao})
        return JsonResponse({"alterado": True, **montar_tabela(apuracao)})

    def salvar_view(self, request, pk):
        if request.method != "POST":
            return JsonResponse({"erro": "Use POST."}, status=405)
        apuracao = self._apuracao(request, pk, editar=True)
        if apuracao is None:
            return self._negado()
        try:
            valor = salvar_celula(apuracao, self._corpo(request))
        except ValidationError as erro:
            return JsonResponse({"erro": " ".join(erro.messages)}, status=400)
        apuracao.refresh_from_db(fields=["versao"])
        return JsonResponse({"ok": True, "valor": valor, "versao": apuracao.versao})

    def adicionar_view(self, request, pk):
        if request.method != "POST":
            return JsonResponse({"erro": "Use POST."}, status=405)
        apuracao = self._apuracao(request, pk, editar=True)
        if apuracao is None:
            return self._negado()
        dados = self._corpo(request)
        try:
            if dados.get("tipo") == "candidato":
                novo = adicionar_candidato(apuracao, dados.get("cargo"), dados.get("nome"),
                                           dados.get("numero", ""))
            elif dados.get("tipo") == "urna":
                novo = adicionar_urna(apuracao, dados.get("local"), dados.get("secoes", ""))
            else:
                raise ValidationError("Tipo invalido.")
        except ValidationError as erro:
            return JsonResponse({"erro": " ".join(erro.messages)}, status=400)
        return JsonResponse({"ok": True, "id": novo.pk})

    def remover_view(self, request, pk):
        if request.method != "POST":
            return JsonResponse({"erro": "Use POST."}, status=405)
        apuracao = self._apuracao(request, pk, editar=True)
        if apuracao is None:
            return self._negado()
        dados = self._corpo(request)
        if dados.get("tipo") == "candidato":
            alvo = Candidato.objects.filter(pk=dados.get("id"), cargo__apuracao=apuracao).first()
        elif dados.get("tipo") == "urna":
            alvo = Urna.objects.filter(pk=dados.get("id"), local__apuracao=apuracao).first()
        else:
            alvo = None
        if alvo is None:
            return JsonResponse({"erro": "Item nao encontrado."}, status=404)
        alvo.delete()
        return JsonResponse({"ok": True})


class UrnaInline(admin.TabularInline):
    model = Urna
    extra = 0
    fields = ("secoes", "aptos", "comparecimento", "faltosos", "ordem")


@admin.register(LocalVotacao)
class LocalVotacaoAdmin(admin.ModelAdmin):
    list_display = ("nome", "apuracao", "ordem", "total_urnas")
    list_filter = ("apuracao",)
    list_editable = ("ordem",)
    search_fields = ("nome",)
    inlines = [UrnaInline]

    @admin.display(description="urnas")
    def total_urnas(self, obj):
        return obj.urnas.count()


class CandidatoInline(admin.TabularInline):
    model = Candidato
    extra = 0
    fields = ("nome", "numero", "partido", "ordem", "referencia")


@admin.register(Cargo)
class CargoAdmin(admin.ModelAdmin):
    list_display = ("nome", "apuracao", "ordem", "total_candidatos")
    list_filter = ("apuracao",)
    list_editable = ("ordem",)
    inlines = [CandidatoInline]

    @admin.display(description="candidatos")
    def total_candidatos(self, obj):
        return obj.candidatos.count()


@admin.register(Candidato)
class CandidatoAdmin(admin.ModelAdmin):
    list_display = ("nome", "numero", "partido", "cargo", "ordem")
    list_filter = ("cargo__apuracao", "cargo")
    list_editable = ("ordem",)
    search_fields = ("nome", "numero", "partido")
