from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sincronizar_grupos_ia(sender, **kwargs):
    from .forms import garantir_grupos_ia

    garantir_grupos_ia()


class IaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia"
    verbose_name = "Inteligência Artificial"

    def ready(self):
        post_migrate.connect(
            _sincronizar_grupos_ia,
            sender=self,
            dispatch_uid="ia.sincronizar_grupos_ia",
        )
