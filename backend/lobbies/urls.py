from django.urls import path
from . import views

app_name = "lobbies"

urlpatterns = [
    path("", views.lobby_list, name="list"),   # GET and POST
    path("current/", views.current, name="current"),  # the lobby you are in
    path("<int:lobby_id>/", views.lobby_detail, name="detail"),
    path("<int:lobby_id>/join/", views.join, name="join"),
    path("<int:lobby_id>/leave/", views.leave, name="leave"),
    path("<int:lobby_id>/kick/", views.kick, name="kick"),
    path("<int:lobby_id>/transfer-admin/", views.transfer_admin, name="transfer-admin"),
    path("<int:lobby_id>/start/", views.start, name="start"),
]