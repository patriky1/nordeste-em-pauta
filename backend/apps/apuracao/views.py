"""API publica (somente leitura) usada pelo site.

GET /api/apuracao/                 -> apuracoes publicadas
GET /api/apuracao/<slug>/          -> tabela completa
GET /api/apuracao/<slug>/?versao=N -> {"alterado": false} se nada mudou desde a versao N
                                      (o site consulta a cada poucos segundos: tempo real)
"""
from django.http import Http404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Apuracao
from .services import montar_tabela


def visiveis(request):
    consulta = Apuracao.objects.all()
    usuario = request.user
    if not (usuario.is_authenticated and usuario.is_staff):
        consulta = consulta.filter(publicada=True)
    return consulta


class ApuracaoListaView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response([{
            "slug": a.slug, "titulo": a.titulo, "ano": a.ano, "publicada": a.publicada,
            "versao": a.versao, "atualizado_em": a.atualizado_em.isoformat(),
        } for a in visiveis(request)])


class ApuracaoDetalheView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        apuracao = visiveis(request).filter(slug=slug).first()
        if apuracao is None:
            raise Http404
        versao = request.query_params.get("versao")
        if versao is not None and versao.isdigit() and int(versao) == apuracao.versao:
            return Response({"alterado": False, "versao": apuracao.versao})
        return Response({"alterado": True, **montar_tabela(apuracao)})
