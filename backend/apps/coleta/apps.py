from django.apps import AppConfig


class ColetaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.coleta"
    verbose_name = "Coleta automatica de noticias"

    def ready(self):
        # no `runserver`, coleta sozinha a cada COLETA_INTERVALO_MINUTOS (agendador_embutido.py)
        from .agendador_embutido import iniciar_se_preciso

        iniciar_se_preciso()
