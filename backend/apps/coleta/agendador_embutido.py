"""Coleta automatica DENTRO do `runserver`: sem Redis, sem Celery e sem terminal extra.

Com COLETA_AGENDADOR_EMBUTIDO=True (padrao), basta

    python manage.py runserver

para o servidor subir junto uma thread em segundo plano que coleta as noticias a cada
COLETA_INTERVALO_MINUTOS. Ela executa o mesmo `sincronizar_todas` de
`manage.py coletar_noticias` (mesma trava, mesmos logs, mesma deduplicacao).

Como decide a hora de coletar: olha no banco a ultima coleta de cada fonte ativa. Se
alguma fonte nunca foi coletada ou esta ha mais de um intervalo sem coleta, coleta agora;
senao espera. Por isso reiniciar o runserver (o autoreload faz isso a cada arquivo salvo)
NAO dispara uma coleta nova toda vez, e uma fonte recem-cadastrada e coletada em ~1 min.

So liga no `runserver` (no processo que atende as requisicoes, nao no vigia do
autoreload). Em producao (gunicorn) quem agenda e o Celery Beat; testes e outros
comandos (`migrate`, `shell`...) nunca iniciam a thread.
"""
import logging
import os
import sys
import threading

from django.conf import settings
from django.db import connections
from django.db.models import Max, Min

from .agendamento import intervalo

logger = logging.getLogger("apps.coleta")

ATRASO_INICIAL = 5        # segundos: deixa o servidor terminar de subir antes de coletar
VERIFICAR_A_CADA = 60     # segundos entre verificacoes (consulta barata no banco)

_thread = None
_parar = threading.Event()
_inicio = threading.Lock()


def deve_iniciar(argv=None, ambiente=None):
    """True so no processo do runserver que atende as requisicoes."""
    if not getattr(settings, "COLETA_AGENDADOR_EMBUTIDO", True):
        return False
    argv = sys.argv if argv is None else argv
    ambiente = os.environ if ambiente is None else ambiente
    if len(argv) < 2 or argv[1] != "runserver":
        return False
    # com autoreload ha dois processos: o vigia (sem RUN_MAIN) e o servidor (RUN_MAIN=true)
    return "--noreload" in argv or ambiente.get("RUN_MAIN") == "true"


def segundos_ate_proxima(agora=None):
    """Segundos ate a proxima coleta (0 = agora). None se nao ha fonte ativa."""
    from django.utils import timezone

    from .models import FonteNoticia

    fontes = FonteNoticia.objects.filter(ativa=True).annotate(ultima=Max("execucoes__iniciada_em"))
    if not fontes.exists():
        return None
    if fontes.filter(ultima__isnull=True).exists():
        return 0  # fonte nova, ainda nunca coletada
    mais_antiga = fontes.aggregate(mais_antiga=Min("ultima"))["mais_antiga"]
    agora = agora or timezone.now()
    return max((mais_antiga + intervalo() - agora).total_seconds(), 0)


def rodada():
    """Uma verificacao: coleta se estiver na hora. Devolve quantos segundos esperar."""
    from .services import sincronizar_todas

    try:
        faltam = segundos_ate_proxima()
        if faltam is None:
            return VERIFICAR_A_CADA
        if faltam > 0:
            return min(faltam, VERIFICAR_A_CADA)
        resumo = sincronizar_todas()
        if not resumo["executada"]:
            logger.info("Coleta automatica adiada: %s", resumo["motivo"])
        return VERIFICAR_A_CADA
    except Exception:
        logger.exception("Falha na coleta automatica; tenta de novo em %ss.", VERIFICAR_A_CADA)
        return VERIFICAR_A_CADA
    finally:
        _fechar_conexoes()


def _fechar_conexoes():
    """Fecha as conexoes desta thread entre os ciclos (nunca no meio de uma transacao)."""
    for conexao in connections.all(initialized_only=True):
        if not conexao.in_atomic_block:
            conexao.close()


def _laco():
    if _parar.wait(ATRASO_INICIAL):
        return
    while not _parar.is_set():
        _parar.wait(max(rodada(), 1))


def iniciar():
    """Sobe a thread (uma so por processo). Devolve True se iniciou agora."""
    global _thread
    with _inicio:
        if _thread is not None and _thread.is_alive():
            return False
        _parar.clear()
        _thread = threading.Thread(target=_laco, name="coleta-automatica", daemon=True)
        _thread.start()
    logger.info("Coleta automatica ativa: a cada %s min, dentro do runserver "
                "(desligue com COLETA_AGENDADOR_EMBUTIDO=False).",
                settings.COLETA_INTERVALO_MINUTOS)
    return True


def parar():
    _parar.set()


def iniciar_se_preciso():
    return iniciar() if deve_iniciar() else False
