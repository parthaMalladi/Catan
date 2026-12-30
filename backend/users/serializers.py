# users/serializers.py
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from .models import Player, User


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    display_name = serializers.CharField(max_length=200, required=False, write_only=True)

    class Meta:
        model = User
        fields = ["username", "email", "password", "display_name"]

    def validate(self, data):
        validate_password(data["password"], User(username=data["username"], email=data.get("email", "")))
        return data

    @transaction.atomic  # create both or neither
    def create(self, data):
        display_name = data.pop("display_name", data["username"])
        user = User.objects.create_user(**data)
        Player.objects.create(user=user, display_name=display_name)
        return user


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="player.display_name", max_length=200)
    games_played = serializers.IntegerField(source="player.games_played", read_only=True)
    games_won = serializers.IntegerField(source="player.games_won", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "display_name", "games_played", "games_won"]
        read_only_fields = ["username"]

    def update(self, user, data):
        player_data = data.pop("player", {})
        if player_data:
            Player.objects.update_or_create(user=user, defaults=player_data)
        return super().update(user, data)