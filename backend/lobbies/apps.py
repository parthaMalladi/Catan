from django.apps import AppConfig


class LobbiesConfig(AppConfig):
    name = 'lobbies'

    # Django calls this once at startup; importing the file switches the signals on.
    def ready(self):
        from . import signals  # noqa: F401
