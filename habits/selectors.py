from datetime import date
from datetime import timedelta

from django.db.models import Count, Max, Prefetch, Q

from django.utils.translation import gettext_lazy as _

from .models import Habit, HabitEntry


HABIT_FILTERS = (("active", _("Active")), ("inactive", _("Inactive")))


def get_habits_for_list(*, query="", state=""):
    habits = Habit.objects.all()
    if query:
        habits = habits.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if state in {"active", "inactive"}:
        habits = habits.filter(is_active=state == "active")
    return habits.order_by("-is_active", "name", "pk").prefetch_related(
        Prefetch("entries", queryset=HabitEntry.objects.order_by("-date", "-updated_at", "-pk")[:1],
                 to_attr="latest_entries")
    )


def get_habit_by_slug(slug):
    return Habit.objects.filter(slug=slug)


def get_recent_entries_for_habit(habit, limit=7):
    return habit.entries.order_by("-date", "-updated_at")[:limit]


def get_last_completed_date(habit):
    entry = habit.entries.filter(value__gt=0).order_by("-date").first()
    return entry.date if entry else None


def get_weekly_completion_count(habit, *, today=None):
    today = today or date.today()
    start = today - timedelta(days=6)
    return habit.entries.filter(date__range=(start, today), value__gt=0).count()


def get_current_streak(habit, *, today=None):
    today = today or date.today()
    completed_dates = set(
        habit.entries.filter(date__lte=today, value__gt=0).values_list("date", flat=True)
    )

    if today not in completed_dates:
        return 0

    streak = 0
    current_day = today
    while current_day in completed_dates:
        streak += 1
        current_day -= timedelta(days=1)
    return streak


def get_habit_progress(habit, *, today=None):
    today = today or date.today()
    return {
        "current_streak": get_current_streak(habit, today=today),
        "last_completed_date": get_last_completed_date(habit),
        "weekly_completion_count": get_weekly_completion_count(habit, today=today),
    }


def get_habit_entry_for_date(habit, day):
    return habit.entries.filter(date=day).first()


def get_habit_detail_context(habit, *, today=None, limit=7):
    today = today or date.today()
    return {
        "todays_entry": get_habit_entry_for_date(habit, today),
        "recent_entries": get_recent_entries_for_habit(habit, limit=limit),
        "progress": get_habit_progress(habit, today=today),
    }


def get_today_habits(today):
    """Batch today's entries, period totals and the dates needed for streaks."""
    positive = Q(entries__value__gt=0)
    habits = list(Habit.objects.filter(is_active=True).annotate(
        last_done=Max("entries__date", filter=positive & Q(entries__date__lte=today)),
        week_count=Count("entries", filter=positive & Q(entries__date__range=(today - timedelta(days=6), today))),
    ).prefetch_related(Prefetch("entries", queryset=HabitEntry.objects.filter(date=today), to_attr="today_entries"))
      .order_by("name", "pk"))
    streaks = {habit.pk: 1 for habit in habits if habit.today_entries and habit.today_entries[0].value > 0}
    # Stream date pairs only for active streaks; a gap ends the streak.
    # No per-habit round trips and no whole history of ORM objects in memory.
    dates = HabitEntry.objects.filter(habit_id__in=streaks, date__lt=today, value__gt=0)
    for habit_id, day in dates.order_by("habit_id", "-date").values_list("habit_id", "date").iterator():
        if (today - day).days == streaks[habit_id]:
            streaks[habit_id] += 1
    for habit in habits:
        habit.progress = {
            "current_streak": streaks.get(habit.pk, 0), "last_completed_date": habit.last_done,
            "weekly_completion_count": habit.week_count,
        }
    return habits
