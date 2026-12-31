import json
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from datetime import timedelta
from math import isfinite
from threading import BoundedSemaphore
from time import monotonic
from urllib.parse import urljoin, urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from django.conf import settings
from django.db.models import Avg, Count, F, Max, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _, gettext_noop, ngettext

from core.report_dates import FIRST_WEEK, LAST_WEEK
from goals.models import Goal
from habits.models import Habit, HabitEntry
from habits.selectors import get_today_habits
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


# Redirects must never forward service credentials, even back to the same host.
class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def urlopen(request, *, timeout):
    return build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=timeout)


def _web_url(url):
    try:
        parts = urlsplit(url)
        return bool(
            parts.scheme in {"http", "https"} and parts.hostname
            and not parts.username and not parts.password
            and parts.port != 0 and not any(ch.isspace() for ch in url)
        )
    except (TypeError, ValueError):
        return False


# Bound unfinished requests across concurrent page renders; a provider that
# never finishes cannot allocate an unbounded number of network workers.
_HTTP_SLOTS = BoundedSemaphore(18)


def _read_json(url, *, timeout, max_bytes, token=""):
    if not _web_url(url):
        raise ValueError("Invalid endpoint")
    headers = {"Accept": "application/json"}
    if token:
        # The token is never attached to a redirect or embedded in a URL.
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    if not _HTTP_SLOTS.acquire(blocking=False):
        raise TimeoutError("Integration capacity exhausted")
    deadline = monotonic() + timeout
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.getcode()
            if not 200 <= status < 300 or response.headers.get_content_type() != "application/json":
                raise ValueError("Invalid response")
            declared_size = response.headers.get("Content-Length")
            if declared_size is not None:
                declared_size = int(declared_size)
                if not 0 <= declared_size <= max_bytes:
                    raise ValueError("Invalid response length")
            # A bounded read detects overflow rather than parsing a truncated
            # prefix. Read incrementally to enforce an overall body deadline.
            read_chunk = getattr(response, "read1", response.read)
            raw = bytearray()
            while len(raw) <= max_bytes:
                if monotonic() >= deadline:
                    raise TimeoutError("Integration deadline exceeded")
                chunk = read_chunk(min(8192, max_bytes + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) > max_bytes or (declared_size is not None and declared_size != len(raw)):
                raise ValueError("Invalid response length")
    finally:
        _HTTP_SLOTS.release()
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Invalid response")
    return status, payload


def _health_result(*, configured=True, ok=False, label="Offline", status_code=None, detail=""):
    return dict(configured=configured, ok=ok, label=label, status_code=status_code, detail=detail)


def _probe_endpoint(url, *, timeout, service_id):
    if not url:
        return _health_result(configured=False, ok=None, label="Not configured")
    try:
        code, payload = _read_json(url, timeout=timeout, max_bytes=8192)
        ok = payload.get("status") == "ok" and payload.get("service", service_id) == service_id
        return _health_result(ok=ok, label="Online" if ok else "Degraded", status_code=code)
    except HTTPError as exc:
        exc.close()
        return _health_result(label="HTTP error", status_code=exc.code)
    except (URLError, OSError):
        return _health_result()
    except (ValueError, TypeError):
        return _health_result(label="Invalid response")


def _summary_result(*, ok=False, label="Unavailable", detail=""):
    return dict(ok=ok, label=label, metrics=[], recent_items=[], links=[], detail=detail)


def _valid_summary(payload, service_id):
    if payload.get("status") != "ok" or payload.get("service") != service_id:
        return False
    generated_at = payload.get("generated_at")
    if not isinstance(generated_at, str) or not parse_datetime(generated_at):
        return False
    for field in ("metrics", "recent_items", "links"):
        items = payload.get(field)
        if not isinstance(items, list):
            return False
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("label"), str):
                return False
            if field == "metrics":
                value = item.get("value")
                if not isinstance(value, (str, int, float, bool)) or (
                    isinstance(value, float) and not isfinite(value)
                ):
                    return False
            elif not isinstance(item.get("url"), str) or (
                "detail" in item and not isinstance(item["detail"], str)
            ):
                return False
    return True


def _parse_summary(payload, service_id):
    if not _valid_summary(payload, service_id):
        return _summary_result(detail="Invalid response")
    return {
        "ok": True,
        "label": "Loaded",
        "metrics": payload["metrics"][:6],
        "recent_items": payload["recent_items"][:3],
        "links": payload["links"][:3],
        "detail": "ok",
        "generated_at": payload["generated_at"],
    }


def _fetch_summary(url, *, timeout, service_id, token=""):
    if not url:
        return _summary_result(ok=None, label="Not configured")
    if service_id in {"dev_dashboard", "knowledge_system"} and not token:
        return _summary_result(detail="Authorization required")
    try:
        _, payload = _read_json(url, timeout=timeout, max_bytes=65536, token=token)
        return _parse_summary(payload, service_id)
    except HTTPError as exc:
        exc.close()
        return _summary_result(detail="Authorization required" if exc.code in {401, 403} else f"HTTP {exc.code}")
    except (ValueError, TypeError, URLError, OSError):
        return _summary_result(detail="Invalid or unavailable response")


def _with_public_urls(summary, *, public_base_url):
    def normalize_link(item):
        # Do not render non-web or off-service URLs supplied by a response.
        url = item.get("url", "")
        try:
            target = urljoin(f"{public_base_url.rstrip('/')}/", url)
            if (
                url and _web_url(target) and _web_url(public_base_url)
                and urlsplit(target).netloc == urlsplit(public_base_url).netloc
                and urlsplit(target).scheme == urlsplit(public_base_url).scheme
            ):
                return {**item, "url": target}
        except (ValueError, TypeError):
            pass
        return {**item, "url": ""}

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


def get_ecosystem_service_panel(*, include_summaries=False):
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
        if include_summaries:
            url = settings.ECOSYSTEM_SUMMARY_URLS.get(service_id)
            # Without an explicitly configured self-endpoint, the authenticated
            # local page can reuse its own read layer, with no network or token.
            if service_id != "dev_dashboard" or url:
                token = (
                    settings.ECOSYSTEM_SUMMARY_TOKENS.get(service_id, "")
                    if service_id in {"dev_dashboard", "knowledge_system"} else ""
                )
                summary_specs.append((service_id, url, token))

    endpoint_results = {}
    summary_results = {}
    max_workers = min(len(endpoint_specs) + len(summary_specs), 10) or 1
    executor = ThreadPoolExecutor(max_workers=max_workers)
    try:
        future_map = {
            executor.submit(_probe_endpoint, url, timeout=timeout, service_id=service_id): (service_id, kind)
            for service_id, kind, url in endpoint_specs
        }
        future_map.update({
            executor.submit(_fetch_summary, url, timeout=timeout, service_id=service_id, token=token):
                (service_id, "summary")
            for service_id, url, token in summary_specs
        })
        # Socket timeouts alone do not bound slow responses. Stop waiting at
        # the panel deadline, and let any in-flight bounded HTTP operation end.
        done, _ = wait(future_map, timeout=timeout * 2)
        for future, (service_id, kind) in future_map.items():
            fallback = _summary_result() if kind == "summary" else _health_result()
            if future in done:
                try:
                    result = future.result()
                except Exception:
                    result = fallback
            else:
                result = fallback
            if kind == "summary":
                summary_results[service_id] = result
            else:
                endpoint_results[(service_id, kind)] = result
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    if include_summaries and any(
        app["id"] == "dev_dashboard" for app in apps
    ) and not settings.ECOSYSTEM_SUMMARY_URLS.get("dev_dashboard"):
        from core.views import build_ecosystem_summary

        summary_results["dev_dashboard"] = _parse_summary(
            build_ecosystem_summary(), "dev_dashboard"
        )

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
                _summary_result(
                    ok=None,
                    label="Not configured" if include_summaries else "Sign in required",
                ),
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

    # Keep historical activity even after a habit is retired. An active habit
    # without any entries remains visible with zero completions.
    period = Q(entries__date__range=(week_start, week_end))
    habits = list(Habit.objects.annotate(
        weekly_completion_count=Count("entries", filter=period & Q(entries__value__gt=0)),
        period_entries=Count("entries", filter=period),
        last_completed_date=Max("entries__date", filter=period & Q(entries__value__gt=0)),
    ).filter(Q(is_active=True) | Q(period_entries__gt=0)).order_by("name", "pk"))

    habits_with_no_completions = [habit for habit in habits if habit.weekly_completion_count == 0]
    habits_completed_multiple_times = [habit for habit in habits if habit.weekly_completion_count >= 2]
    total_weekly_habit_completions = sum(habit.weekly_completion_count for habit in habits)

    review_query = DailyReview.objects.filter(date__range=(week_start, week_end)).order_by("date")
    review_averages = review_query.aggregate(
        overall_score_avg=Avg("overall_score"),
        energy_level_avg=Avg("energy_level"),
        focus_score_avg=Avg("focus_score"),
    )

    reviews_this_week = list(review_query)
    review_days = {review.date for review in reviews_this_week}
    habit_days = {
        row["date"]: row
        for row in HabitEntry.objects.filter(date__range=(week_start, week_end))
        .values("date").annotate(entries=Count("pk"), positive=Count("pk", filter=Q(value__gt=0)))
        .order_by("date")
    }
    week_days = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        row = habit_days.get(day, {})
        week_days.append({"date": day, "entries": row.get("entries", 0), "positive": row.get("positive", 0),
                          "reviewed": day in review_days, "is_today": day == timezone.localdate()})
    active_goals = Goal.objects.filter(status="active", is_archived=False).order_by("deadline", "-created_at")
    goals_completed_this_week = Goal.objects.filter(completed_at__date__range=(week_start, week_end)).order_by(
        "-completed_at"
    )
    goals_near_deadline = active_goals.filter(deadline__range=(week_start, week_end))

    active_projects = ProjectSnapshot.objects.filter(is_active=True).order_by("name")
    stale_projects = (active_projects.filter(last_updated__lt=week_start - timedelta(days=14))
                      if (week_start - date.min).days >= 14 else active_projects.none())

    if week_start < current_week_start:
        week_label = gettext_noop("past week")
    elif week_start > current_week_start:
        week_label = gettext_noop("future week")
    else:
        week_label = gettext_noop("current week")

    return {
        "reference_date": reference_date,
        "week_start": week_start,
        "week_end": week_end,
        "current_week_start": current_week_start,
        "current_week_end": current_week_end,
        "is_current_week": week_start == current_week_start,
        "week_label": week_label,
        "previous_week_url": _build_week_link(week_start - timedelta(days=1)) if week_start > FIRST_WEEK else None,
        "next_week_url": _build_week_link(week_end + timedelta(days=1)) if week_start < LAST_WEEK else None,
        "current_week_url": reverse("dashboard:weekly"),
        "habits": habits,
        "habits_with_no_completions": habits_with_no_completions,
        "habits_completed_multiple_times": habits_completed_multiple_times,
        "total_weekly_habit_completions": total_weekly_habit_completions,
        "review_count": len(reviews_this_week),
        "week_days": week_days,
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


def get_daily_widgets(*, today):
    today_habits = get_today_habits(today)
    # Show actionable missing entries before recorded ones. Keep stable name order
    # within each group; daily logging should not require hunting down the button.
    today_habits.sort(key=lambda habit: bool(habit.today_entries))
    goals = Goal.objects.filter(status="active", is_archived=False).order_by(
        F("deadline").asc(nulls_last=True), "-created_at", "pk",
    )
    top_active_goals = goals[:5]
    projects = ProjectSnapshot.objects.filter(is_active=True).order_by("name", "pk")
    active_projects = projects[:5]
    todays_review = DailyReview.objects.filter(date=today).first()
    habits_needing_log = [habit for habit in today_habits if not habit.today_entries]
    urgent_goal = goals.filter(deadline__isnull=False).first()
    missing_step = projects.filter(next_step="").first()
    attention_items = []

    if habits_needing_log:
        attention_items.append(
            {
                "title": _("Log today's habits"),
                "description": ngettext("%(count)d habit still needs an entry.", "%(count)d habits still need an entry.", len(habits_needing_log)) % {"count": len(habits_needing_log)},
                "action_label": _("Go to habits"),
                "action_url": f"{reverse('dashboard:home')}#dashboard-today-habits",
            }
        )

    if todays_review is None:
        attention_items.append(
            {
                "title": _("Finish today's review"),
                "description": _("Capture wins, problems, lessons, and tomorrow's plan before the day ends."),
                "action_label": _("Open review"),
                "action_url": reverse("reviews:today"),
            }
        )

    if urgent_goal:
        attention_items.append(
            {
                "title": _("Check goal deadlines"),
                "description": _("%(title)s is the nearest active goal with a deadline.") % {"title": urgent_goal.title},
                "action_label": _("View goal"),
                "action_url": reverse("goals:detail", args=[urgent_goal.slug]),
            }
        )

    if missing_step:
        attention_items.append(
            {
                "title": _("Set the next step"),
                "description": _("%(name)s is active but missing a clear next step.") % {"name": missing_step.name},
                "action_label": _("View project"),
                "action_url": reverse("projects_overview:detail", args=[missing_step.slug]),
            }
        )

    completed = sum(1 for habit in today_habits if habit.today_entries and habit.today_entries[0].value > 0)
    targets_reached = sum(
        1 for habit in today_habits if habit.today_entries
        and habit.today_entries[0].value > 0 and habit.today_entries[0].value >= habit.target_count
    )
    return {
        "today": today,
        "today_habits": today_habits,
        "habits_needing_log": habits_needing_log,
        "today_habits_count": len(today_habits),
        "completed_habits_count": completed,
        "target_habits_count": targets_reached,
        "todays_review": todays_review,
        "top_active_goals": top_active_goals,
        "active_projects": active_projects,
        "active_project_count": projects.count(),
        "attention_items": attention_items,
        "daily_completion_percent": round(100 * completed / len(today_habits)) if today_habits else 0,
    }


def get_dashboard_context(*, today=None, include_ecosystem=True):
    return {
        **get_daily_widgets(today=today or timezone.localdate()),
        "ecosystem_service_panel": get_ecosystem_service_panel(include_summaries=True) if include_ecosystem else None,
    }
