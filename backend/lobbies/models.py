from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Lobby(models.Model):
    name = models.CharField(max_length=200)
    admin = models.ForeignKey(
        "users.Player",
        on_delete=models.CASCADE,
        related_name="hosted_lobbies",
    )

    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.WAITING,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    max_players = models.PositiveSmallIntegerField(default=4)

    def __str__(self):
        return f"{self.name} ({self.status})"


class LobbyPlayer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        KICKED = "KICKED", "Kicked"
        LEFT = "LEFT", "Left"

    # Many-to-one: a Lobby can have multiple LobbyPlayers
    lobby = models.ForeignKey(
        Lobby,
        on_delete=models.CASCADE,
        related_name="lobby_players",
    )

    # Many-to-one (constrained to 1 per lobby): allows history & rejoining across lobbies
    player = models.ForeignKey(
        "users.Player",
        on_delete=models.CASCADE,
        related_name="lobby_memberships",
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    joined_at = models.DateTimeField(auto_now_add=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # At most one LobbyPlayer row for a given player in a given lobby
            models.UniqueConstraint(
                fields=["lobby", "player"],
                name="unique_player_per_lobby",
            ),
            # A player can only be ACTIVE in one lobby at a time
            models.UniqueConstraint(
                fields=["player"],
                condition=Q(status="ACTIVE"),
                name="unique_active_lobby_per_player",
            ),
        ]

    def clean(self):
        super().clean()

        # Enforce capacity against players currently occupying a seat (ACTIVE or DISCONNECTED)
        if self._state.adding and self.lobby_id and self.status in {
            self.Status.ACTIVE,
            self.Status.DISCONNECTED,
        }:
            occupied_count = self.lobby.lobby_players.filter(
                status__in=[self.Status.ACTIVE, self.Status.DISCONNECTED]
            ).count()
            if occupied_count >= self.lobby.max_players:
                raise ValidationError(
                    f"Lobby '{self.lobby.name}' is already full (max {self.lobby.max_players} players)."
                )

        # Keep left_at consistent with status
        if self.status == self.Status.ACTIVE:
            self.left_at = None
        elif self.left_at is None:
            self.left_at = timezone.now()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.player.display_name} in {self.lobby.name} ({self.status})"