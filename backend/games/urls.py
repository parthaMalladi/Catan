from django.urls import path
from . import views

app_name = "games"

urlpatterns = [
    path("<int:game_id>/", views.game_detail, name="detail"),
    path("<int:game_id>/board/", views.board, name="board"),
    path("<int:game_id>/players/", views.players, name="players"),
    path("<int:game_id>/roll/", views.roll, name="roll"),
    path("<int:game_id>/build/", views.build, name="build"),
    path("<int:game_id>/trade/", views.trade, name="trade"),
    path("<int:game_id>/buy-development-card/", views.buy_development_card, name="buy-development-card"),
    path("<int:game_id>/end-turn/", views.end_turn, name="end-turn"),
    path("<int:game_id>/place-settlement/", views.place_settlement, name="place-settlement"),
    path("<int:game_id>/place-road/", views.place_road, name="place-road"),
]