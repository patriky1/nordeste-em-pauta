from django.urls import path

from .views import ApuracaoDetalheView, ApuracaoListaView

urlpatterns = [
    path("apuracao/", ApuracaoListaView.as_view(), name="apuracao-lista"),
    path("apuracao/<slug:slug>/", ApuracaoDetalheView.as_view(), name="apuracao-detalhe"),
]
