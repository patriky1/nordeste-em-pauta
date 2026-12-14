"""Le DATABASE_URL (Neon, Render, Supabase...) no formato que o Django espera."""
from urllib.parse import parse_qsl, unquote, urlsplit


def banco_da_url(url):
    """postgresql://usuario:senha@host:porta/banco?sslmode=require -> dict de DATABASES."""
    partes = urlsplit(url.strip().strip("'\""))
    nome = unquote(partes.path.lstrip("/"))
    if partes.scheme not in {"postgres", "postgresql"} or not partes.hostname or not nome:
        # sem repetir a URL na mensagem: ela contem a senha
        raise ValueError("DATABASE_URL invalida: use postgresql://usuario:senha@host/banco")

    host = partes.hostname
    if host.endswith(".neon.tech"):
        # O endereco "-pooler" do Neon usa PgBouncer em modo transacao, onde a trava da
        # coleta (advisory lock, ver apps/coleta/trava.py) nao funciona: usa o direto.
        host = host.replace("-pooler.", ".", 1)

    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": nome,
        "USER": unquote(partes.username or ""),
        "PASSWORD": unquote(partes.password or ""),
        "HOST": host,
        "PORT": str(partes.port or 5432),
        "CONN_MAX_AGE": 60,
        # bancos gratuitos dormem e derrubam conexoes: testa antes de reaproveitar
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": dict(parse_qsl(partes.query)),
    }
