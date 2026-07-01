from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone

from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview


def healthz(request):
    return JsonResponse({"status": "ok", "service": "dev_dashboard"})


def ecosystem_summary(_request):
    today = timezone.localdate()
    active_goals = Goal.objects.filter(status="active", is_archived=False)
    active_projects = ProjectSnapshot.objects.filter(is_active=True)
    today_habit_entries = HabitEntry.objects.filter(date=today, value__gt=0)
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
            "detail": f"{goal.get_priority_display()} priority goal",
            "url": reverse("goals:detail", kwargs={"slug": goal.slug}),
        }
        for goal in latest_goals[: max(0, 3 - len(recent_items))]
    )

    return JsonResponse(
        {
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
    )
