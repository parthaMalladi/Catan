# AbstractUser is Django's built-in user (username, email, password, etc.), made to be extended.
from django.contrib.auth.models import AbstractUser
# "models" holds the base Model class and all the field types (the ORM).
from django.db import models


# Each model class becomes a database table. [Django]
class User(AbstractUser):
    # A date-and-time column; auto_now_add fills it once, when the row is first created.
    # (AbstractUser already has a similar "date_joined" field.)
    created_at = models.DateTimeField(auto_now_add=True)

    # __str__ is plain Python: what to show when the object is printed. Django's admin uses it.
    def __str__(self):
        # Show the username.
        return self.username


# A second table for game data, kept apart from login data.
class Player(models.Model):
    # A link where one User has exactly one Player, and the reverse. [Django]
    user = models.OneToOneField(
        # The model being linked to.
        User,
        # If the User is deleted, delete this Player too.
        on_delete=models.CASCADE,
        # Lets you go backwards with user.player.
        related_name="player",
    )

    # A short text column with a length limit.
    display_name = models.CharField(max_length=200)
    # A whole number that can't be negative, starting at 0.
    games_played = models.PositiveIntegerField(default=0)
    # Same idea, for wins.
    games_won = models.PositiveIntegerField(default=0)

    # What to show when a Player is printed.
    def __str__(self):
        # Show the display name.
        return self.display_name