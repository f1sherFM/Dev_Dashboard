import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from datetime import timedelta
from urllib.parse import urljoin
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from django.conf import settings
from django.db.models import Avg
from django.db.models import Prefetch
from django.urls import reverse
from django.utils import timezone

from goals.models import Goal
from habits.models import Habit, HabitEntry
from habits.selectors import get_habit_progress
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview
from reviews.selectors import get_weekly_reflection


ECOSYSTEM_SERVICE_META = {
    "dev_dashboard": {
        "role": "Command center",
        "description": "Daily execution, goals, habits, reviews, and project direction.",
    },
    "knowledge_system": {
        "role": "Thinking workspace",
        "description": "Structured notes, search, and knowledge workflows.",
    },
    "knowledge_base": {
        "role": "Personal library",
        "description": "Long-lived reference materials, notes, favorites, and profiles.",
    },
    "team_task_manager": {
        "role": "Execution layer",
        "description": "Workspaces, projects, tasks, collaboration, and API surface.",
    },
}


def get_week_range(reference_date=None):
    reference_date = reference_date or timezone.localdate()
    week_start = reference_date - timedelta(days=reference_date.weekday())
    week_end = week_start + timedelta(days=6)
    return week_start, week_end


def _build_week_link(target_date):
    return f"{reverse('dashboard:weekly')}?date={target_date.isoformat()}"


def _probe_endpoint(url, *, timeout):
    if not url:
        return {
            "configured": False,
            "ok": None,
            "label": "Not configured",
            "status_code": None,
            "detail": "",
        }

    try:
        with urlopen(url, timeout=timeout) as response:
            status_code = getattr(response, "status", response.getcode())
            raw_body = response.read(512).decode("utf-8", errors="replace")
    except HTTPError as exc:
        return {
            "configured": True,
            "ok": False,
            "label": "HTTP error",
            "status_code": exc.code,
            "detail": f"HTTP {exc.code}",
        }
    except (TimeoutError, URLError, OSError) as exc:
        return {
            "configured": True,
            "ok": False,
            "label": "Offline",
            "status_code": None,
            "detail": exc.__class__.__name__,
        }

    payload = {}
    if raw_body:
        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            payload = {}

    payload_status = str(payload.get("status", "")).lower()
    ok = 200 <= status_code < 300 and payload_status not in {"error", "fail", "failed", "down"}

    return {
        "configured": True,
        "ok": ok,
        "label": "Online" if ok else "Degraded",
        "status_code": status_code,
        "detail": payload_status or f"HTTP {status_code}",
    }


def _fetch_summary(url, *, timeout):
    if not url:
        return {
            "ok": None,
            "label": "Not configured",
            "metrics": [],
            "recent_items": [],
            "links": [],
            "detail": "",
        }

    try:
        with urlopen(url, timeout=timeout) as response:
            status_code = getattr(response, "status", response.getcode())
            raw_body = response.read(4096).decode("utf-8", errors="replace")
    except HTTPError as exc:
        return {
            "ok": False,
            "label": "Unavailable",
            "metrics": [],
            "recent_items": [],
            "links": [],
            "detail": f"HTTP {exc.code}",
        }
    except (TimeoutError, URLError, OSError) as exc:
        return {
            "ok": False,
            "label": "Unavailable",
            "metrics": [],
            "recent_items": [],
            "links": [],
            "detail": exc.__class__.__name__,
        }

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        payload = {}

    status = str(payload.get("status", "")).lower()
    ok = 200 <= status_code < 300 and status not in {"error", "fail", "failed", "down"}

    return {
        "ok": ok,
        "label": "Loaded" if ok else "Unavailable",
        "metrics": payload.get("metrics", [])[:6],
        "recent_items": payload.get("recent_items", [])[:3],
        "links": payload.get("links", [])[:3],
        "detail": status or f"HTTP {status_code}",
        "generated_at": payload.get("generated_at"),
    }


def _with_public_urls(summary, *, public_base_url):
    def normalize_link(item):
        url = item.get("url", "")
        if url:
            item = {**item, "url": urljoin(f"{public_base_url.rstrip('/')}/", url)}
        return item

    return {
        **summary,
        "recent_items": [normalize_link(item) for item in summary["recent_items"]],
        "links": [normalize_link(item) for item in summary["links"]],
    }


def _status_class(check):
    if check["ok"] is True:
        return "success"
    if check["ok"] is None:
        return "neutral"
    return "danger"


def get_ecosystem_service_panel():
    apps = list(settings.ECOSYSTEM_APPS)
    timeout = settings.ECOSYSTEM_HEALTH_TIMEOUT
    endpoint_specs = []
    summary_specs = []

    for app in apps:
        service_id = app["id"]
        endpoint_specs.append((service_id, "live", settings.ECOSYSTEM_HEALTH_URLS.get(service_id)))
        readiness_url = settings.ECOSYSTEM_READINESS_URLS.get(service_id)
        if readiness_url:
            endpoint_specs.append((service_id, "ready", readiness_url))
        summary_specs.append((service_id, settings.ECOSYSTEM_SUMMARY_URLS.get(service_id)))

    endpoint_results = {}
    summary_results = {}
    max_workers = min(len(endpoint_specs) + len(summary_specs), 10) or 1
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_probe_endpoint, url, timeout=timeout): (service_id, kind)
            for service_id, kind, url in endpoint_specs
        }
        future_map.update(
            {
                executor.submit(_fetch_summary, url, timeout=timeout): (service_id, "summary")
                for service_id, url in summary_specs
            }
        )
        for future in as_completed(future_map):
            service_id, kind = future_map[future]
            if kind == "summary":
                summary_results[service_id] = future.result()
            else:
                endpoint_results[(service_id, kind)] = future.result()

    services = []
    for app in apps:
        service_id = app["id"]
        meta = ECOSYSTEM_SERVICE_META.get(service_id, {})
        live = endpoint_results.get(
            (service_id, "live"),
            {"configured": False, "ok": None, "label": "Not configured", "status_code": None, "detail": ""},
        )
        ready = endpoint_results.get((service_id, "ready"))
        summary = _with_public_urls(
            summary_results.get(
                service_id,
                {
                    "ok": None,
                    "label": "Not configured",
                    "metrics": [],
                    "recent_items": [],
                    "links": [],
                    "detail": "",
                },
            ),
            public_base_url=app["url"],
        )
        is_current = service_id == settings.ECOSYSTEM_CURRENT_SERVICE
        is_healthy = live["ok"] is True and (ready is None or ready["ok"] is True)

        services.append(
            {
                "id": service_id,
                "label": app["label"],
                "url": app["url"],
                "role": meta.get("role", app["label"]),
                "description": meta.get("description", ""),
                "is_current": is_current,
                "is_healthy": is_healthy,
                "live": {**live, "class": _status_class(live)},
                "ready": {**ready, "class": _status_class(ready)} if ready else None,
                "summary": {**summary, "class": _status_class(summary)},
            }
        )

    healthy_count = sum(1 for service in services if service["is_healthy"])
    return {
        "services": services,
        "healthy_count": healthy_count,
        "total_count": len(services),
        "all_healthy": healthy_count == len(services),
        "checked_at": timezone.now(),
    }


def get_weekly_summary(reference_date=None):
    reference_date = reference_date or timezone.localdate()
    week_start, week_end = get_week_range(reference_date=reference_date)
    current_week_start, current_week_end = get_week_range(reference_date=timezone.localdate())
    weekly_reflection = get_weekly_reflection(reference_date=reference_date)

    habits = list(Habit.objects.filter(is_active=True).order_by("name"))
    for habit in habits:
        weekly_count = habit.entries.filter(date__range=(week_start, week_end), value__gt=0).count()
        habit.weekly_completion_count = weekly_count
        habit.last_completed_date = get_habit_progress(habit, today=week_end)["last_completed_date"]

    habits_with_no_completions = [habit for habit in habits if habit.weekly_completion_count == 0]
    habits_completed_multiple_times = [habit for habit in habits if habit.weekly_completion_count >= 2]
    total_weekly_habit_completions = sum(habit.weekly_completion_count for habit in habits)

    reviews_this_week = DailyReview.objects.filter(date__range=(week_start, week_end)).order_by("date")
    review_averages = reviews_this_week.aggregate(
        overall_score_avg=Avg("overall_score"),
        energy_level_avg=Avg("energy_level"),
        focus_score_avg=Avg("focus_score"),
    )

    active_goals = Goal.objects.filter(status="active", is_archived=False).order_by("deadline", "-created_at")
    goals_completed_this_week = Goal.objects.filter(completed_at__date__range=(week_start, week_end)).order_by(
        "-completed_at"
    )
    goals_near_deadline = active_goals.filter(deadline__range=(week_start, week_end))

    active_projects = ProjectSnapshot.objects.filter(is_active=True).order_by("name")
    stale_projects = active_projects.filter(last_updated__lt=week_start - timedelta(days=14))

    if week_start < current_week_start:
        week_label = "past week"
    elif week_start > current_week_start:
        week_label = "future week"
    else:
        week_label = "current week"

    return {
        "reference_date": reference_date,
        "week_start": week_start,
        "week_end": week_end,
        "current_week_start": current_week_start,
        "current_week_end": current_week_end,
        "is_current_week": week_start == current_week_start,
        "week_label": week_label,
        "previous_week_url": _build_week_link(week_start - timedelta(days=1)),
        "next_week_url": _build_week_link(week_end + timedelta(days=1)),
        "current_week_url": reverse("dashboard:weekly"),
        "habits": habits,
        "habits_with_no_completions": habits_with_no_completions,
        "habits_completed_multiple_times": habits_completed_multiple_times,
        "total_weekly_habit_completions": total_weekly_habit_completions,
        "review_count": reviews_this_week.count(),
        "review_dates": [review.date for review in reviews_this_week],
        "review_averages": review_averages,
        "weekly_reflection": weekly_reflection,
        "weekly_reflection_url": f"{reverse('reviews:weekly-reflection')}?date={week_start.isoformat()}",
        "active_goals": active_goals,
        "goals_completed_this_week": goals_completed_this_week,
        "goals_near_deadline": goals_near_deadline,
        "active_projects": active_projects,
        "stale_projects": stale_projects,
    }


def get_dashboard_context(*, today=None, include_ecosystem=True):
    today = today or timezone.localdate()

    today_habits = Habit.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            "entries", queryset=HabitEntry.objects.filter(date=today),
            to_attr="today_entries",
        )
    )
    today_habits = list(today_habits)
    for habit in today_habits:
        habit.today_entries = [entry for entry in habit.today_entries if entry.date == today]
        habit.progress = get_habit_progress(habit, today=today)
    top_active_goals = Goal.objects.filter(
        status="active",
        is_archived=False,
    ).order_by("deadline", "-created_at")[:5]
    active_projects = ProjectSnapshot.objects.filter(is_active=True).order_by("name")[:5]
    todays_review = DailyReview.objects.filter(date=today).first()
    habits_needing_log = [habit for habit in today_habits if not habit.today_entries]
    urgent_goals = [goal for goal in top_active_goals if goal.deadline][:3]
    attention_items = []

    if habits_needing_log:
        attention_items.append(
            {
                "title": "Log today's habits",
                "description": f"{len(habits_needing_log)} habit(s) still need an entry.",
                "action_label": "Open habits",
                "action_url": reverse("habits:list"),
            }
        )

    if todays_review is None:
        attention_items.append(
            {
                "title": "Finish today's review",
                "description": "Capture wins, problems, lessons, and tomorrow's plan before the day ends.",
                "action_label": "Open review",
                "action_url": reverse("reviews:today"),
            }
        )

    if urgent_goals:
        attention_items.append(
            {
                "title": "Check goal deadlines",
                "description": f"{urgent_goals[0].title} is the nearest active goal with a deadline.",
                "action_label": "View goals",
                "action_url": reverse("goals:list"),
            }
        )

    if active_projects and not active_projects[0].next_step:
        attention_items.append(
            {
                "title": "Set the next step",
                "description": f"{active_projects[0].name} is active but missing a clear next step.",
                "action_label": "Open projects",
                "action_url": reverse("projects_overview:list"),
            }
        )

    return {
        "ecosystem_service_panel": get_ecosystem_service_panel() if include_ecosystem else None,
        "today": today,
        "today_habits": today_habits,
        "habits_needing_log": habits_needing_log,
        "today_habits_count": len(today_habits),
        "completed_habits_count": sum(
            1 for habit in today_habits if habit.today_entries and habit.today_entries[0].value > 0
        ),
        "todays_review": todays_review,
        "top_active_goals": top_active_goals,
        "active_projects": active_projects,
        "attention_items": attention_items,
        "daily_completion_percent": (
            round(
                (
                    sum(
                        1
                        for habit in today_habits
                        if habit.today_entries and habit.today_entries[0].value > 0
                    )
                    / len(today_habits)
                )
                * 100
            )
            if today_habits
            else 0
        ),
    }
