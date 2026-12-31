from django.urls import path

from core.slugs import detail_routes

from .views import (
    goal_create_view,
    goal_detail_view,
    goal_list_view,
    goal_update_view,
)

app_name = "goals"

urlpatterns = [
    path("", goal_list_view, name="list"),
    path("create/", goal_create_view, name="create"),
    *detail_routes(goal_detail_view),
    path("<slug:slug>/edit/", goal_update_view, name="edit"),
]
