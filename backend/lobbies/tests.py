# Run with: python manage.py test
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient, APITestCase

from games.models import Game
from users.models import Player, User

from . import services
from .models import Lobby, LobbyPlayer

URL = "/api/lobbies/"


class LobbyTests(APITestCase):
    # Runs before each test: five players, each with their own logged-in client.
    def setUp(self):
        # No passwords: hashing them is slow and these tests never log in with one.
        # An extra account first, so User ids and Player ids don't match by luck.
        self.superuser = User.objects.create_superuser("root")
        self.players, self.clients = [], []
        for i in range(5):
            user = User.objects.create_user(f"login{i}")
            self.players.append(Player.objects.create(user=user, display_name=f"Player {i}"))
            client = APIClient()
            client.force_authenticate(User.objects.get(pk=user.pk))
            self.clients.append(client)

    # Player 0 creates a lobby and the next (members - 1) players join it.
    def make_lobby(self, members=1, **data):
        res = self.clients[0].post(URL, {"name": "Test", **data}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        for i in range(1, members):
            self.assertEqual(self.act(i, res.data["id"], "join").status_code, 200)
        return res.data["id"]

    # Player i performs an action, optionally aimed at another player.
    def act(self, i, lobby_id, action, target=None):
        body = {} if target is None else {"player_id": self.players[target].pk}
        return self.clients[i].post(f"{URL}{lobby_id}/{action}/", body, format="json")

    def test_creator_is_admin_and_only_player_data_is_shown(self):
        lobby_id = self.make_lobby()
        data = self.clients[1].get(f"{URL}{lobby_id}/").data
        self.assertEqual(data["admin_id"], self.players[0].pk)
        self.assertEqual(
            data["players"],
            [{"id": self.players[0].pk, "display_name": "Player 0", "games_played": 0, "games_won": 0}],
        )

    def test_max_players_must_be_2_to_4(self):
        for size in (0, 1, 5):
            res = self.clients[0].post(URL, {"name": "Bad", "max_players": size}, format="json")
            self.assertEqual(res.status_code, 400)

    def test_login_and_player_required(self):
        self.assertEqual(APIClient().get(URL).status_code, 403)
        client = APIClient()
        client.force_authenticate(self.superuser)
        self.assertEqual(client.get(URL).status_code, 403)

    def test_full_lobby_rejects_new_and_returning_players(self):
        lobby_id = self.make_lobby(members=2, max_players=2)
        self.assertEqual(self.act(2, lobby_id, "join").status_code, 400)
        self.assertEqual(self.clients[2].get(URL).data, [])
        # Player 1 leaves, player 2 takes the seat, player 1 can't squeeze back in.
        self.act(1, lobby_id, "leave")
        self.assertEqual(self.act(2, lobby_id, "join").status_code, 200)
        self.assertEqual(self.act(1, lobby_id, "join").status_code, 400)
        # The model itself refuses too.
        old = LobbyPlayer.objects.get(player=self.players[1])
        old.status = "ACTIVE"
        with self.assertRaises(ValidationError):
            old.save()

    def test_can_leave_and_rejoin(self):
        lobby_id = self.make_lobby(members=2)
        self.act(1, lobby_id, "leave")
        self.assertIsNone(self.clients[1].get(f"{URL}current/").data["lobby"])
        self.assertEqual(self.act(1, lobby_id, "join").status_code, 200)
        self.assertEqual(self.clients[1].get(f"{URL}current/").data["lobby"]["id"], lobby_id)

    def test_only_one_lobby_at_a_time(self):
        lobby_id = self.make_lobby()
        self.assertEqual(self.clients[0].post(URL, {"name": "Two"}).status_code, 400)
        self.clients[1].post(URL, {"name": "Other"})
        self.assertEqual(self.act(1, lobby_id, "join").status_code, 400)

    def test_admin_leaving_promotes_someone_and_last_leaver_deletes_lobby(self):
        lobby_id = self.make_lobby(members=3)
        self.act(0, lobby_id, "leave")
        remaining = {self.players[1].pk, self.players[2].pk}
        self.assertIn(Lobby.objects.get(pk=lobby_id).admin_id, remaining)
        self.act(1, lobby_id, "leave")
        self.assertEqual(Lobby.objects.get(pk=lobby_id).admin_id, self.players[2].pk)
        self.act(2, lobby_id, "leave")
        self.assertFalse(Lobby.objects.filter(pk=lobby_id).exists())

    def test_kick_is_admin_only_and_permanent(self):
        lobby_id = self.make_lobby(members=3)
        self.assertEqual(self.act(1, lobby_id, "kick", target=2).status_code, 403)
        self.assertEqual(self.act(0, lobby_id, "kick", target=0).status_code, 400)
        self.assertEqual(self.act(0, lobby_id, "kick", target=4).status_code, 400)
        self.assertEqual(self.act(0, lobby_id, "kick").status_code, 400)
        self.assertEqual(self.act(0, lobby_id, "kick", target=2).status_code, 200)
        self.assertEqual(self.act(2, lobby_id, "join").status_code, 403)
        self.assertEqual(self.clients[2].get(URL).data, [])
        # They are still free to play elsewhere.
        self.assertEqual(self.clients[2].post(URL, {"name": "Mine"}).status_code, 201)

    def test_transfer_admin(self):
        lobby_id = self.make_lobby(members=2)
        self.assertEqual(self.act(1, lobby_id, "transfer-admin", target=0).status_code, 403)
        self.assertEqual(self.act(0, lobby_id, "transfer-admin", target=2).status_code, 400)
        res = self.act(0, lobby_id, "transfer-admin", target=1)
        self.assertEqual(res.data["admin_id"], self.players[1].pk)
        self.assertEqual(self.act(0, lobby_id, "kick", target=1).status_code, 403)

    def test_start(self):
        lobby_id = self.make_lobby()
        self.assertEqual(self.act(0, lobby_id, "start").status_code, 400)  # only 1 player
        self.act(1, lobby_id, "join")
        self.assertEqual(self.act(1, lobby_id, "start").status_code, 403)  # not admin
        res = self.act(0, lobby_id, "start")
        self.assertEqual(res.data["status"], "IN_PROGRESS")
        self.assertEqual(Game.objects.get(pk=res.data["game_id"]).players.count(), 2)
        # Closed to newcomers, and can't be started twice.
        self.assertEqual(self.act(2, lobby_id, "join").status_code, 400)
        self.assertEqual(self.act(0, lobby_id, "start").status_code, 400)
        self.assertEqual(self.clients[2].get(URL).data, [])

    def test_everyone_leaving_a_started_lobby_deletes_it_but_keeps_the_game(self):
        lobby_id = self.make_lobby(members=2)
        self.act(0, lobby_id, "start")
        self.act(0, lobby_id, "leave")
        self.act(1, lobby_id, "leave")
        self.assertFalse(Lobby.objects.exists())
        self.assertIsNone(Game.objects.get().lobby)

    def test_finishing_frees_the_players(self):
        lobby_id = self.make_lobby(members=2)
        self.act(0, lobby_id, "start")
        services.finish_lobby(lobby_id)
        self.assertEqual(self.clients[0].post(URL, {"name": "Next"}).status_code, 201)

    def test_deleting_accounts(self):
        lobby_id = self.make_lobby(members=2)
        self.act(0, lobby_id, "start")
        self.players[0].user.delete()
        self.assertEqual(Lobby.objects.get(pk=lobby_id).admin_id, self.players[1].pk)
        self.players[1].user.delete()
        self.assertFalse(Lobby.objects.exists())
