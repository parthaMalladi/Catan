# lobbies/services.py
# The rules of the lobby. Views handle requests and responses; the decisions live here.
#
# Every function that changes something is @transaction.atomic: all of its database
# writes succeed together, or none do. select_for_update() locks the row, so two
# requests at the same moment (e.g. two people taking the last seat) go one at a time.
import random

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied

from games.models import Game, GamePlayer
from users.models import Player

from .models import MIN_PLAYERS, Lobby, LobbyPlayer


# Raise this when a rule is broken. DRF turns it into a 400 with {"detail": "..."}.
class LobbyError(APIException):
    status_code = 400


# ---------- Small helpers ----------

# Fetch a lobby and lock it until the transaction ends (404 if it doesn't exist).
def _lock_lobby(lobby_id):
    return get_object_or_404(Lobby.objects.select_for_update(), pk=lobby_id)


# The memberships that currently hold a seat in this lobby.
def _seated(lobby):
    return lobby.lobby_players.filter(status__in=LobbyPlayer.SEATED)


# Stop unless this player isn't in any lobby. Locks the player first, so a
# double-click can't put them in two lobbies.
def _require_no_lobby(player):
    Player.objects.select_for_update().get(pk=player.pk)
    if player.lobby_memberships.filter(status__in=LobbyPlayer.SEATED).exists():
        raise LobbyError("You are already in a lobby. Leave it first.")


# Stop unless this player is the admin and the game hasn't started.
def _require_waiting_admin(lobby, player):
    if lobby.admin_id != player.pk:
        raise PermissionDenied("Only the lobby admin can do that.")
    if lobby.status != Lobby.Status.WAITING:
        raise LobbyError("The game has already started.")


# Find another active member of the lobby, for kicking or handing over admin.
def _get_other_member(lobby, player, target_id):
    if target_id == player.pk:
        raise LobbyError("Choose another player, not yourself.")
    member = lobby.lobby_players.filter(
        player_id=target_id, status=LobbyPlayer.Status.ACTIVE
    ).first()
    if member is None:
        raise LobbyError("That player is not in this lobby.")
    return member


# Tidy up after someone is gone: delete an empty lobby, or replace a missing admin.
def settle_lobby(lobby):
    seated = _seated(lobby)
    if not seated.exists():
        lobby.delete()
    elif not seated.filter(player_id=lobby.admin_id).exists():
        # Any remaining player will do.
        lobby.admin = seated.first().player
        lobby.save()


# ---------- Actions ----------

# Make a lobby. The creator becomes its admin and takes the first seat.
# 'data' is the validated input (name, max_players).
@transaction.atomic
def create_lobby(player, data):
    _require_no_lobby(player)
    lobby = Lobby.objects.create(admin=player, **data)
    LobbyPlayer.objects.create(lobby=lobby, player=player)
    return lobby


# Take a seat in a lobby that is still waiting for players.
@transaction.atomic
def join_lobby(player, lobby_id):
    _require_no_lobby(player)
    lobby = _lock_lobby(lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise LobbyError("This game has already started.")

    # A row already exists if they were in this lobby before.
    membership = lobby.lobby_players.filter(player=player).first()
    if membership and membership.status == LobbyPlayer.Status.KICKED:
        raise PermissionDenied("You were kicked from this lobby and can't rejoin.")
    if _seated(lobby).count() >= lobby.max_players:
        raise LobbyError("This lobby is full.")

    # Reuse the old row, or start a new one.
    if membership is None:
        membership = LobbyPlayer(lobby=lobby, player=player)
    membership.status = LobbyPlayer.Status.ACTIVE
    membership.joined_at = timezone.now()
    membership.save()
    return lobby


# Give up your seat. settle_lobby then replaces the admin or deletes the lobby if needed.
@transaction.atomic
def leave_lobby(player, lobby_id):
    lobby = _lock_lobby(lobby_id)
    membership = _seated(lobby).filter(player=player).first()
    if membership is None:
        raise LobbyError("You are not in this lobby.")
    membership.status = LobbyPlayer.Status.LEFT
    membership.save()
    settle_lobby(lobby)


# Admin only: remove a player for good. The KICKED row is what blocks them from rejoining.
@transaction.atomic
def kick_player(player, lobby_id, target_id):
    lobby = _lock_lobby(lobby_id)
    _require_waiting_admin(lobby, player)
    membership = _get_other_member(lobby, player, target_id)
    membership.status = LobbyPlayer.Status.KICKED
    membership.save()
    return lobby


# Admin only: hand the admin role to someone else in the lobby.
@transaction.atomic
def transfer_admin(player, lobby_id, target_id):
    lobby = _lock_lobby(lobby_id)
    _require_waiting_admin(lobby, player)
    lobby.admin = _get_other_member(lobby, player, target_id).player
    lobby.save()
    return lobby


# Admin only: close the lobby to newcomers and create the Game with its players.
# The board and the first turn will belong to the games app.
@transaction.atomic
def start_game(player, lobby_id):
    lobby = _lock_lobby(lobby_id)
    _require_waiting_admin(lobby, player)

    members = list(lobby.lobby_players.filter(status=LobbyPlayer.Status.ACTIVE))
    if not MIN_PLAYERS <= len(members) <= lobby.max_players:
        raise LobbyError(f"You need {MIN_PLAYERS} to {lobby.max_players} players to start.")

    lobby.status = Lobby.Status.IN_PROGRESS
    lobby.save()

    game = Game.objects.create(lobby=lobby, started_at=timezone.now())
    # Random turn order; colors are handed out in that order.
    random.shuffle(members)
    for order, (member, color) in enumerate(zip(members, GamePlayer.Color.values), start=1):
        GamePlayer.objects.create(
            game=game, player_id=member.player_id, player_order=order, color=color
        )
    return lobby


# For the games app to call when a game ends (nothing calls it yet).
# Frees every seat so the players can join another lobby. The lobby is kept as history.
@transaction.atomic
def finish_lobby(lobby_id):
    lobby = _lock_lobby(lobby_id)
    lobby.status = Lobby.Status.COMPLETED
    lobby.save()
    for membership in _seated(lobby):
        membership.status = LobbyPlayer.Status.LEFT
        membership.save()
    return lobby
