# users/serializers.py
# A serializer converts between JSON and Python objects, and checks incoming data.
# Serializers come from Django REST Framework (DRF), an add-on to Django.

# Django's password rules (length, too common, etc.), configured in settings.py.
from django.contrib.auth.password_validation import validate_password
# Lets several database writes succeed or fail together.
from django.db import transaction
# DRF's serializer classes and fields.
from rest_framework import serializers

# Your own models. The dot means "from this same folder".
from .models import Player, User


# Handles sign-up. ModelSerializer builds fields from a model for you. [DRF]
class RegisterSerializer(serializers.ModelSerializer):
    # write_only: accepted as input but never sent back in a response.
    password = serializers.CharField(write_only=True)
    # Not a User column (it belongs to Player), so it is declared by hand. Optional.
    display_name = serializers.CharField(max_length=200, required=False, write_only=True)

    # Meta is the settings block for the class. [Django / DRF convention]
    class Meta:
        # Build this serializer from the User model.
        model = User
        # The only fields this serializer deals with.
        fields = ["username", "email", "password", "display_name"]

    # DRF calls this after each field has passed its own checks.
    def validate(self, data):
        # The unsaved User lets Django reject passwords too similar to the username or email.
        validate_password(data["password"], User(username=data["username"], email=data.get("email", "")))
        # validate must hand the data back.
        return data

    # If anything inside fails, undo every write. [Django]
    @transaction.atomic  # create both or neither
    # Runs when the view calls serializer.save() for a new object.
    def create(self, data):
        # Take display_name out (User has no such field); fall back to the username.
        display_name = data.pop("display_name", data["username"])
        # create_user hashes the password. Plain User.objects.create would store it as raw text.
        user = User.objects.create_user(**data)
        # Make the matching Player row.
        Player.objects.create(user=user, display_name=display_name)
        # save() in the view receives this.
        return user


# Handles showing and editing a profile.
class UserSerializer(serializers.ModelSerializer):
    # The id other players know you by. The User id is only for logging in, so it isn't sent.
    player_id = serializers.IntegerField(source="player.id", read_only=True)
    # source="player.display_name" means: read and write this on the linked Player.
    display_name = serializers.CharField(source="player.display_name", max_length=200)
    # read_only: shown in responses, ignored if the client sends it.
    games_played = serializers.IntegerField(source="player.games_played", read_only=True)
    # Same for wins, so users can't give themselves victories.
    games_won = serializers.IntegerField(source="player.games_won", read_only=True)

    # Settings block again.
    class Meta:
        # Based on User.
        model = User
        # What appears in the JSON.
        fields = ["player_id", "username", "email", "display_name", "games_played", "games_won"]
        # Username can be seen but not changed.
        read_only_fields = ["username"]

    # Runs when save() is called on an existing object.
    def update(self, user, data):
        # Dotted sources arrive nested, like {"player": {"display_name": "..."}}.
        player_data = data.pop("player", {})
        # Only touch Player if something for it was sent.
        if player_data:
            # Update this user's Player, or create it if missing.
            Player.objects.update_or_create(user=user, defaults=player_data)
        # Let DRF's normal update handle the User fields (email).
        return super().update(user, data)