from django import forms
from django.contrib import admin

from .midia import LIMITE_BYTES, LIMITE_MB
from .models import (
    Anuncio,
    AtualizacaoAoVivo,
    CoberturaAoVivo,
    Fonte,
    Midia,
    Noticia,
    Video,
)


class FonteInline(admin.TabularInline):
    model = Fonte
    extra = 1


class MidiaInline(admin.TabularInline):
    model = Midia
    extra = 1


@admin.register(Noticia)
class NoticiaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "autor", "status", "destaque",
                    "breaking_news", "visualizacoes", "data_publicacao")
    list_filter = ("status", "categoria", "destaque", "breaking_news", "exclusivo",
                   "fonte_externa")
    search_fields = ("titulo", "subtitulo", "resumo", "conteudo", "url_original")
    autocomplete_fields = ("autor", "categoria", "tags")
    prepopulated_fields = {"slug": ("titulo",)}
    date_hierarchy = "data_publicacao"
    inlines = [FonteInline, MidiaInline]
    readonly_fields = ("visualizacoes", "tempo_leitura", "criado_em", "atualizado_em",
                       "hash_conteudo")
    list_select_related = ("categoria", "autor", "fonte_externa")


class AtualizacaoInline(admin.TabularInline):
    model = AtualizacaoAoVivo
    extra = 1


@admin.register(CoberturaAoVivo)
class CoberturaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "status", "iniciada_em")
    list_filter = ("status", "categoria")
    search_fields = ("titulo",)
    inlines = [AtualizacaoInline]


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "plataforma", "publicado", "publicado_em")
    list_filter = ("plataforma", "publicado", "categoria")
    search_fields = ("titulo", "descricao")


class AnuncioForm(forms.ModelForm):
    class Meta:
        model = Anuncio
        fields = "__all__"
        help_texts = {
            "imagem": f"PNG, JPG, WEBP ou GIF animado, com ate {LIMITE_MB} MB.",
            "imagem_url": "Opcional: endereco da imagem na internet. Nao e o site do anunciante.",
            "url_destino": "Site, WhatsApp ou Instagram que abre ao clicar no banner.",
        }

    def clean_imagem(self):
        imagem = self.cleaned_data.get("imagem")
        if imagem and "imagem" in self.changed_data and imagem.size > LIMITE_BYTES:
            raise forms.ValidationError(f"A imagem precisa ter no maximo {LIMITE_MB} MB.")
        return imagem


@admin.register(Anuncio)
class AnuncioAdmin(admin.ModelAdmin):
    form = AnuncioForm
    list_display = ("titulo", "anunciante", "posicao", "ativo", "impressoes", "cliques")
    list_filter = ("posicao", "ativo")
    search_fields = ("titulo", "anunciante")
