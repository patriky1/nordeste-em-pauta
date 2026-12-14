from django.apps import AppConfig


class ApuracaoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.apuracao"
    verbose_name = "Apuracao de votos"

    def ready(self):
        from . import signals  # noqa: F401  (incrementa a versao a cada alteracao)
