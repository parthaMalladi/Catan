# lobbies/signals.py
# A signal runs a function automatically when something happens to a model.
from django.db.models.signals import post_delete
from django.dispatch import receiver

from users.models import Player

from .models import Lobby
from .services import settle_lobby


# When an account is deleted, any lobby it was running has no admin (SET_NULL).
# Pick a new admin, or delete the lobby if nobody is left. Finished lobbies are history.
@receiver(post_delete, sender=Player)
def replace_deleted_admin(sender, **kwargs):
    for lobby in Lobby.objects.filter(admin=None).exclude(status=Lobby.Status.COMPLETED):
        settle_lobby(lobby)
