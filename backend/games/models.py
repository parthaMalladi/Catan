from django.db import models


def default_resources() -> dict[str, int]:
    return {
        "brick": 0,
        "wood": 0,
        "sheep": 0,
        "wheat": 0,
        "ore": 0,
    }


class Game(models.Model):
    class Status(models.TextChoices):
        SETUP = "SETUP", "Setup"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    class Phase(models.TextChoices):
        INITIAL_PLACEMENT = "INITIAL_PLACEMENT", "Initial Placement"
        NORMAL_GAMEPLAY = "NORMAL_GAMEPLAY", "Normal Gameplay"

    # Empty lobbies get deleted; SET_NULL keeps the game record when that happens.
    lobby = models.ForeignKey(
        "lobbies.Lobby",
        on_delete=models.SET_NULL,
        null=True,
        related_name="games",
    )
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.SETUP,
    )
    current_player = models.ForeignKey(
        "GamePlayer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_in_games",
    )
    current_phase = models.CharField(
        max_length=25,
        choices=Phase.choices,
        default=Phase.INITIAL_PLACEMENT,
    )
    turn_number = models.PositiveIntegerField(default=0)
    winner = models.ForeignKey(
        "GamePlayer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="won_games",
    )
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Game #{self.pk} (Lobby {self.lobby_id} - {self.status})"


class GamePlayer(models.Model):
    class Color(models.TextChoices):
        RED = "RED", "Red"
        BLUE = "BLUE", "Blue"
        ORANGE = "ORANGE", "Orange"
        WHITE = "WHITE", "White"

    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="players",
    )
    player = models.ForeignKey(
        "users.Player",
        on_delete=models.CASCADE,
        related_name="game_participations",
    )
    player_order = models.PositiveSmallIntegerField()
    color = models.CharField(max_length=10, choices=Color.choices)
    victory_points = models.PositiveSmallIntegerField(default=0)
    resources = models.JSONField(default=default_resources)
    is_connected = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "player"],
                name="unique_player_per_game",
            ),
            models.UniqueConstraint(
                fields=["game", "player_order"],
                name="unique_player_order_per_game",
            ),
            models.UniqueConstraint(
                fields=["game", "color"],
                name="unique_color_per_game",
            ),
        ]
        ordering = ["player_order"]

    def __str__(self):
        return f"{self.player.display_name} in Game #{self.game_id} ({self.color})"


class Board(models.Model):
    game = models.OneToOneField(
        Game,
        on_delete=models.CASCADE,
        related_name="board",
    )
    layout = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"Board for Game #{self.game_id}"


class Tile(models.Model):
    class ResourceType(models.TextChoices):
        BRICK = "BRICK", "Brick"
        WOOD = "WOOD", "Wood"
        SHEEP = "SHEEP", "Sheep"
        WHEAT = "WHEAT", "Wheat"
        ORE = "ORE", "Ore"
        DESERT = "DESERT", "Desert"

    board = models.ForeignKey(
        Board,
        on_delete=models.CASCADE,
        related_name="tiles",
    )
    resource_type = models.CharField(
        max_length=10,
        choices=ResourceType.choices,
    )
    number_token = models.PositiveSmallIntegerField(null=True, blank=True)
    # Optional spatial coordinates for hex grids (e.g. axial q, r or tile index)
    q = models.SmallIntegerField(default=0)
    r = models.SmallIntegerField(default=0)
    has_robber = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["board", "q", "r"],
                name="unique_tile_coord_per_board",
            ),
        ]

    def __str__(self):
        token = self.number_token if self.number_token is not None else "ROBBER"
        return f"{self.resource_type} ({token}) on Board #{self.board_id}"


class Building(models.Model):
    class BuildingType(models.TextChoices):
        SETTLEMENT = "SETTLEMENT", "Settlement"
        CITY = "CITY", "City"

    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="buildings",
    )
    player = models.ForeignKey(
        GamePlayer,
        on_delete=models.CASCADE,
        related_name="buildings",
    )
    building_type = models.CharField(
        max_length=12,
        choices=BuildingType.choices,
        default=BuildingType.SETTLEMENT,
    )
    # Vertex key (e.g. canonical coordinate string or board vertex ID)
    location = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "location"],
                name="unique_building_location_per_game",
            ),
        ]

    def __str__(self):
        return f"{self.building_type} at {self.location} (Game #{self.game_id})"


class Road(models.Model):
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="roads",
    )
    player = models.ForeignKey(
        GamePlayer,
        on_delete=models.CASCADE,
        related_name="roads",
    )
    # Canonical edge key (e.g. sorted pair of vertex IDs)
    location = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "location"],
                name="unique_road_location_per_game",
            ),
        ]

    def __str__(self):
        return f"Road at {self.location} (Game #{self.game_id})"


class Turn(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"

    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name="turns",
    )
    player = models.ForeignKey(
        GamePlayer,
        on_delete=models.CASCADE,
        related_name="turns",
    )
    turn_number = models.PositiveIntegerField()
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "turn_number"],
                name="unique_turn_number_per_game",
            ),
        ]
        ordering = ["turn_number"]

    def __str__(self):
        return f"Game #{self.game_id} Turn {self.turn_number} ({self.status})"