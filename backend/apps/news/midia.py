"""Guarda no banco de dados os arquivos enviados pelo painel (banners, capas, fotos).

A Vercel nao deixa a aplicacao gravar arquivos em disco. Com MIDIA_NO_BANCO=True (ligado
sozinho na Vercel) cada envio vai para a tabela ArquivoEnviado e e servido em /media/.
Fora dela (computador local, Docker) continua valendo a pasta media/.
"""
import mimetypes
import uuid
from pathlib import PurePosixPath

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.http import Http404, HttpResponse
from django.utils.deconstruct import deconstructible
from django.utils.encoding import filepath_to_uri
from django.utils.http import http_date
from django.views.decorators.http import condition, require_safe

# a Vercel recusa requisicoes acima de 4,5 MB
LIMITE_MB = 4
LIMITE_BYTES = LIMITE_MB * 1024 * 1024
# so estes abrem no navegador; qualquer outro tipo (html, svg...) e baixado como anexo
TIPOS_EXIBIDOS = {"image/png", "image/jpeg", "image/gif", "image/webp", "image/avif"}


def _arquivos():
    from .models import ArquivoEnviado  # o storage carrega antes dos models

    return ArquivoEnviado.objects


@deconstructible
class ArmazenamentoNoBanco(Storage):
    def get_available_name(self, name, max_length=None):
        # nome unico: o endereco pode ficar em cache para sempre
        caminho = PurePosixPath(str(name).replace("\\", "/"))
        unico = f"{caminho.stem}-{uuid.uuid4().hex[:10]}{caminho.suffix.lower()}"
        return super().get_available_name(str(caminho.with_name(unico)), max_length)

    def _save(self, name, content):
        content.seek(0)
        dados = content.read(LIMITE_BYTES + 1)
        if isinstance(dados, str):
            dados = dados.encode()
        if len(dados) > LIMITE_BYTES:
            raise SuspiciousFileOperation(f"Arquivo maior que {LIMITE_MB} MB.")
        tipo = mimetypes.guess_type(name)[0] or "application/octet-stream"
        _arquivos().create(nome=name, tipo=tipo, tamanho=len(dados), conteudo=dados)
        return name

    def _open(self, name, mode="rb"):
        arquivo = _arquivos().filter(nome=name).first()
        if arquivo is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(arquivo.conteudo), name=name)

    def exists(self, name):
        return _arquivos().filter(nome=name).exists()

    def delete(self, name):
        _arquivos().filter(nome=name).delete()

    def size(self, name):
        tamanho = _arquivos().filter(nome=name).values_list("tamanho", flat=True).first()
        if tamanho is None:
            raise FileNotFoundError(name)
        return tamanho

    def url(self, name):
        return settings.MEDIA_URL + filepath_to_uri(name).lstrip("/")


def _data(request, nome):
    return _arquivos().filter(nome=nome).values_list("criado_em", flat=True).first()


@require_safe
@condition(last_modified_func=_data)
def servir_midia(request, nome):
    arquivo = _arquivos().filter(nome=nome).first()
    if arquivo is None:
        raise Http404("Arquivo nao encontrado.")
    exibir = arquivo.tipo in TIPOS_EXIBIDOS
    resposta = HttpResponse(
        bytes(arquivo.conteudo),
        content_type=arquivo.tipo if exibir else "application/octet-stream")
    if not exibir:
        resposta["Content-Disposition"] = "attachment"
    resposta["X-Content-Type-Options"] = "nosniff"
    resposta["Last-Modified"] = http_date(arquivo.criado_em.timestamp())
    # s-maxage: a CDN entrega as proximas visitas sem acordar a API nem o banco
    resposta["Cache-Control"] = "public, max-age=31536000, s-maxage=31536000, immutable"
    return resposta
