# lobbies/permissions.py
from rest_framework.permissions import BasePermission


# Lobbies are made of Players. Registering creates one, but "createsuperuser" doesn't,
# so without this check those accounts would crash on request.user.player.
class HasPlayer(BasePermission):
    message = "Your account has no player yet. Save a display name in your profile first."

    def has_permission(self, request, view):
        return hasattr(request.user, "player")
