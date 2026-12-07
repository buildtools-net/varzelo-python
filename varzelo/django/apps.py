from django.apps import AppConfig


class VarzeloConfig(AppConfig):
    name = "varzelo.django"
    # The default label would be "django", which collides with Django itself.
    label = "varzelo"
    verbose_name = "Varzelo bot protection"
