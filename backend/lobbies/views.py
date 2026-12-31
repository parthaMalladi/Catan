# lobbies/views.py
# Each view reads the request, calls a function in services.py, and returns JSON.
from django.db.models import Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import Lobby, LobbyPlayer
from .permissions import HasPlayer
from .serializers import LobbySerializer, TargetPlayerSerializer


# ---------- Helpers ----------

# Lobbies with their seated players and games loaded up front,
# instead of running extra queries for every lobby in a list.
def lobbies_with_players():
    seated = (
        LobbyPlayer.objects.filter(status__in=LobbyPlayer.SEATED)
        .select_related("player")
        .order_by("joined_at")
    )
    return Lobby.objects.prefetch_related(
        Prefetch("lobby_players", queryset=seated, to_attr="seated_players"),
        "games",
    )


# Load the latest state of one lobby and send it back.
def lobby_response(lobby_id, status=200):
    lobby = get_object_or_404(lobbies_with_players(), pk=lobby_id)
    return Response(LobbySerializer(lobby).data, status=status)


# Read {"player_id": ...} from the request body, or return a 400.
def target_player_id(request):
    serializer = TargetPlayerSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data["player_id"]


# ---------- Views ----------

# GET: lobbies you could join right now. POST: create one.
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def lobby_list(request):
    player = request.user.player
    if request.method == "POST":
        serializer = LobbySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lobby = services.create_lobby(player, serializer.validated_data)
        return lobby_response(lobby.pk, status=201)

    # Not started, not full, and not one this player was kicked from.
    kicked_from = player.lobby_memberships.filter(
        status=LobbyPlayer.Status.KICKED
    ).values("lobby_id")
    lobbies = (
        lobbies_with_players()
        .filter(status=Lobby.Status.WAITING)
        .annotate(
            seats_taken=Count(
                "lobby_players", filter=Q(lobby_players__status__in=LobbyPlayer.SEATED)
            )
        )
        .filter(seats_taken__lt=F("max_players"))
        .exclude(pk__in=kicked_from)
        .order_by("-created_at")
    )
    return Response(LobbySerializer(lobbies, many=True).data)


# The lobby you are in now, or {"lobby": null}. Lets the page recover after a refresh.
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasPlayer])
def current(request):
    membership = request.user.player.lobby_memberships.filter(
        status__in=LobbyPlayer.SEATED
    ).first()
    lobby = membership and lobbies_with_players().filter(pk=membership.lobby_id).first()
    return Response({"lobby": LobbySerializer(lobby).data if lobby else None})


# Look at one lobby.
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasPlayer])
def lobby_detail(request, lobby_id):
    return lobby_response(lobby_id)


# Take a seat.
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def join(request, lobby_id):
    services.join_lobby(request.user.player, lobby_id)
    return lobby_response(lobby_id)


# Give up your seat. 204: nothing to send back (the lobby may not exist any more).
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def leave(request, lobby_id):
    services.leave_lobby(request.user.player, lobby_id)
    return Response(status=204)


# Admin only. Body: {"player_id": ...}
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def kick(request, lobby_id):
    services.kick_player(request.user.player, lobby_id, target_player_id(request))
    return lobby_response(lobby_id)


# Admin only. Body: {"player_id": ...}
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def transfer_admin(request, lobby_id):
    services.transfer_admin(request.user.player, lobby_id, target_player_id(request))
    return lobby_response(lobby_id)


# Admin only. The response includes the new game_id.
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasPlayer])
def start(request, lobby_id):
    services.start_game(request.user.player, lobby_id)
    return lobby_response(lobby_id)
