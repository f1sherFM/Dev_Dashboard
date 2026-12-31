from django.db.models import Q

from django.utils.translation import gettext_lazy as _

from .models import Goal


GOAL_FILTERS = (("active", _("Active")), ("paused", _("Paused")), ("completed", _("Completed")), ("archived", _("Archived")))


def get_goals_for_list(*, query="", state=""):
    goals = Goal.objects.all()
    if query:
        goals = goals.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if state == "archived":
        goals = goals.filter(is_archived=True)
    elif state in {"active", "paused", "completed"}:
        goals = goals.filter(status=state, is_archived=False)
    return goals.order_by("is_archived", "deadline", "-created_at", "pk")


def get_active_goals():
    return Goal.objects.filter(status="active", is_archived=False)


def get_goal_by_slug(slug):
    return Goal.objects.filter(slug=slug)
