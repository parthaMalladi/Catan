# lobbies/serializers.py
from rest_framework import serializers

from users.models import Player

from .models import Lobby


# What players may see about each other. Only Player data: no username or email.
class PlayerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Player
        fields = ["id", "display_name", "games_played", "games_won"]


# Turns a Lobby into JSON, and checks the input when one is created.
# Load lobbies with views.lobbies_with_players(), which prepares 'seated_players'.
class LobbySerializer(serializers.ModelSerializer):
    # A Player id, so it can be compared with players[].id and the user's player_id.
    admin_id = serializers.IntegerField(read_only=True)
    # SerializerMethodField: the value comes from the matching get_... method below.
    players = serializers.SerializerMethodField()
    game_id = serializers.SerializerMethodField()

    class Meta:
        model = Lobby
        fields = [
            "id", "name", "status", "max_players", "created_at",
            "admin_id", "players", "game_id",
        ]
        # Clients can only choose name and max_players.
        read_only_fields = ["status"]

    # Everyone who currently holds a seat.
    def get_players(self, lobby):
        return PlayerSerializer([m.player for m in lobby.seated_players], many=True).data

    # The game this lobby started, or None while it is still waiting.
    def get_game_id(self, lobby):
        return max((game.id for game in lobby.games.all()), default=None)


# Input for kick and transfer-admin: which player to act on.
class TargetPlayerSerializer(serializers.Serializer):
    player_id = serializers.IntegerField()
