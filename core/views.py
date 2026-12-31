from django.conf import settings
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview


def healthz(request):
    return JsonResponse({"status": "ok", "service": "dev_dashboard"})


@never_cache
@require_GET
def ecosystem_summary(request):
    token = settings.NANDE_SUMMARY_TOKEN
    if not token:
        return JsonResponse({"status": "error"}, status=403)
    supplied = request.headers.get("Authorization", "")
    if not constant_time_compare(supplied, f"Bearer {token}"):
        response = JsonResponse({"status": "error"}, status=401)
        response["WWW-Authenticate"] = "Bearer"
        return response

    return JsonResponse(build_ecosystem_summary())


def _canonical_goal_priority(goal):
    with translation.override("en"):
        return goal.get_priority_display()


def build_ecosystem_summary():
    today = timezone.localdate()
    active_goals = Goal.objects.filter(status="active", is_archived=False)
    active_projects = ProjectSnapshot.objects.filter(is_active=True)
    today_habit_entries = HabitEntry.objects.filter(habit__is_active=True, date=today, value__gt=0)
    latest_projects = active_projects.order_by("-updated_at")[:3]
    latest_goals = active_goals.order_by("-updated_at")[:3]
    recent_items = [
        {
            "label": project.name,
            "detail": "Active project",
            "url": reverse("projects_overview:detail", kwargs={"slug": project.slug}),
        }
        for project in latest_projects
    ]
    recent_items.extend(
        {
            "label": goal.title,
            "detail": f"{_canonical_goal_priority(goal)} priority goal",
            "url": reverse("goals:detail", kwargs={"slug": goal.slug}),
        }
        for goal in latest_goals[: max(0, 3 - len(recent_items))]
    )

    return {
        "service": "dev_dashboard",
        "status": "ok",
        "generated_at": timezone.now().isoformat(),
        "metrics": [
            {"label": "Active goals", "value": active_goals.count()},
            {"label": "Active habits", "value": Habit.objects.filter(is_active=True).count()},
            {"label": "Habits logged today", "value": today_habit_entries.values("habit_id").distinct().count()},
            {"label": "Active projects", "value": active_projects.count()},
            {
                "label": "Review today",
                "value": "Done" if DailyReview.objects.filter(date=today).exists() else "Open",
            },
        ],
        "recent_items": recent_items,
        "links": [
            {"label": "Weekly summary", "url": reverse("dashboard:weekly")},
            {"label": "Goals", "url": reverse("goals:list")},
            {"label": "Projects", "url": reverse("projects_overview:list")},
        ],
    }
