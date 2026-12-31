from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

# The size limits for a game of Catan.
MIN_PLAYERS = 2
MAX_PLAYERS = 4


# A room where players gather before (and during) a game.
class Lobby(models.Model):
    name = models.CharField(max_length=200)

    # The player in charge: only they can kick, transfer admin, or start.
    # SET_NULL: deleting the admin's account must not delete everyone's lobby.
    # signals.py then picks a new admin straight away.
    admin = models.ForeignKey(
        "users.Player",
        on_delete=models.SET_NULL,
        null=True,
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

    # Validators give the API a friendly error; the constraint below is the database's own check.
    max_players = models.PositiveSmallIntegerField(
        default=MAX_PLAYERS,
        validators=[MinValueValidator(MIN_PLAYERS), MaxValueValidator(MAX_PLAYERS)],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(max_players__gte=MIN_PLAYERS, max_players__lte=MAX_PLAYERS),
                name="lobby_max_players_in_range",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.status})"


# One player's membership of one lobby. The row is kept after they leave,
# which is how we remember who was kicked.
class LobbyPlayer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        KICKED = "KICKED", "Kicked"
        LEFT = "LEFT", "Left"

    # The statuses that take up a seat. A disconnected player keeps theirs.
    # (Nothing sets DISCONNECTED yet; it is there for live connections later.)
    SEATED = (Status.ACTIVE, Status.DISCONNECTED)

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
            # A player can only hold a seat in one lobby at a time
            models.UniqueConstraint(
                fields=["player"],
                condition=Q(status__in=["ACTIVE", "DISCONNECTED"]),
                name="unique_seat_per_player",
            ),
        ]

    # Checks that involve more than one field. save() below runs this every time.
    def clean(self):
        super().clean()

        # Enforce capacity for new members AND returning ones (whose old row is updated).
        # Excluding our own row stops a seated player from being counted twice.
        if self.lobby_id and self.status in self.SEATED:
            others = self.lobby.lobby_players.filter(status__in=self.SEATED).exclude(pk=self.pk)
            if others.count() >= self.lobby.max_players:
                raise ValidationError(
                    f"Lobby '{self.lobby.name}' is already full (max {self.lobby.max_players} players)."
                )

        # Keep left_at consistent with status
        if self.status in self.SEATED:
            self.left_at = None
        elif self.left_at is None:
            self.left_at = timezone.now()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.player.display_name} in {self.lobby.name} ({self.status})"
