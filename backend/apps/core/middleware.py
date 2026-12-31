"""Cache das listas publicas na CDN da Vercel, para o banco gratuito poder dormir."""
import re

from django.conf import settings
from django.utils.cache import has_vary_header, patch_vary_headers

# So listas iguais para todo visitante. Ficam de fora a materia aberta (conta leitura),
# busca, comentarios, ao vivo, apuracao, contas e paineis.
CAMINHOS = re.compile(
    r"^/api/(news/((latest|most-read|breaking|destaques|carrossel|trending|for-you)/)?"
    r"|categories/([\w-]+/)?|tags/|ads/|analytics/trending/)$"
)


class CacheListasPublicas:
    """Usa `Vercel-CDN-Cache-Control`: so a Vercel obedece; o navegador nao guarda nada.

    Quem esta logado (cabecalho Authorization) sempre recebe a resposta do servidor.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        segundos = settings.API_CACHE_SEGUNDOS
        if segundos <= 0 or request.method != "GET" or not CAMINHOS.match(request.path):
            return resposta
        # copias separadas por site de origem (CORS) e nunca a de visitante para logado
        patch_vary_headers(resposta, ["Origin", "Authorization"])
        if (
            resposta.status_code == 200
            and "Authorization" not in request.headers
            and not resposta.cookies
            and not has_vary_header(resposta, "Cookie")
        ):
            resposta["Vercel-CDN-Cache-Control"] = (
                f"max-age={segundos}, stale-while-revalidate=300"
            )
        return resposta
