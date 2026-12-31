"""Regressions for the NANDE Workbench, not pixel-level snapshots."""
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from dashboard.selectors import get_daily_widgets, get_weekly_summary
from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview


class WorkbenchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="owner")

    def setUp(self):
        self.client.force_login(self.owner)

    def test_positive_entries_and_targets_are_independent(self):
        today = timezone.localdate()
        for name, value in (("zero", 0), ("partial", 1), ("target", 2), ("missing", None)):
            habit = Habit.objects.create(name=name, slug=name, target_count=2)
            if value is not None:
                HabitEntry.objects.create(habit=habit, date=today, value=value, note="keep")
        context = get_daily_widgets(today=today)
        self.assertEqual(context["completed_habits_count"], 2)
        self.assertEqual(context["target_habits_count"], 1)
        self.assertEqual(context["daily_completion_percent"], 50)
        self.assertEqual(len(context["habits_needing_log"]), 1)
        with patch("dashboard.selectors.get_ecosystem_service_panel", return_value=None):
            response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "Partial · logged")
        self.assertContains(response, "Target reached · logged")
        self.assertContains(response, "Logged · no positive progress")
        self.assertContains(response, "Not logged")
        self.assertContains(response, "2 of 4 habits with positive entries")
        self.assertContains(response, 'aria-label="Edit entry for zero"')
        self.assertContains(response, 'aria-label="Log target for missing"')

    def test_correction_retains_existing_note_in_plain_and_htmx_forms(self):
        habit = Habit.objects.create(name="Writing", slug="writing", target_count=2)
        today = timezone.localdate()
        entry = HabitEntry.objects.create(habit=habit, date=today, value=0, note="retain this")
        detail_url = reverse("habits:detail", args=[habit.slug])
        log_url = reverse("habits:log-entry", args=[habit.slug])
        for url, field in ((detail_url, "entry_form"), (log_url, "form")):
            form = self.client.get(url).context[field]
            self.assertEqual(form.initial["value"], 0)
            self.assertEqual(form.initial["note"], "retain this")
        data = {"date": today.isoformat(), "value": 1, "note": entry.note}
        response = self.client.post(log_url, data, HTTP_HX_REQUEST="true")
        self.assertEqual(response.context["form"].initial["note"], entry.note)
        self.assertContains(response, "Partial · Logged today")
        response = self.client.post(log_url, {**data, "value": 2})
        self.assertRedirects(response, detail_url)
        entry.refresh_from_db()
        self.assertEqual((entry.value, entry.note), (2, "retain this"))

    def test_week_strip_respects_selected_dates_and_distinguishes_zero(self):
        monday = date(2026, 9, 7)
        habit = Habit.objects.create(name="Retired", slug="retired", is_active=False)
        for offset, value in ((-1, 8), (0, 0), (1, 2), (7, 9)):
            HabitEntry.objects.create(habit=habit, date=monday + timedelta(days=offset), value=value)
        DailyReview.objects.create(date=monday + timedelta(days=1), mood="good",
                                   energy_level=4, focus_score=5, overall_score=6)
        context = get_weekly_summary(monday)
        self.assertEqual(len(context["week_days"]), 7)
        self.assertEqual([(x["positive"], x["entries"], x["reviewed"]) for x in context["week_days"]],
                         [(0, 1, False), (1, 1, True)] + [(0, 0, False)] * 5)
        self.assertEqual(context["total_weekly_habit_completions"], 1)
        self.assertEqual(context["review_count"], 1)

    def test_past_review_saved_heading_and_current_day_unchanged(self):
        today = timezone.localdate()
        yesterday = today - timedelta(days=1)
        DailyReview.objects.create(date=today, mood="good", energy_level=3, focus_score=4, overall_score=5)
        payload = {"date": yesterday.isoformat(), "mood": "great", "energy_level": 5,
                   "focus_score": 6, "overall_score": 7, "tomorrow_plan": "new plan"}
        for hx in (False, True):
            response = self.client.post(reverse("reviews:today"), payload, HTTP_HX_REQUEST="true" if hx else "")
            self.assertEqual(response.context["target"], yesterday)
            self.assertContains(response, "Saved review for")
            self.assertContains(response, "Editing a different day")
            self.assertEqual(response.context["review"].date, yesterday)
        self.assertEqual(DailyReview.objects.get(date=today).focus_score, 4)
        self.assertEqual(DailyReview.objects.get(date=yesterday).tomorrow_plan, "new plan")

    def test_filters_pagination_and_default_archive_visibility(self):
        for i in range(32):
            Goal.objects.create(title=f"Build C++ & docs #{i}", slug=f"g{i}", type="learning")
        Goal.objects.create(title="Build C++ & docs archived", slug="archive", type="learning", is_archived=True)
        url = reverse("goals:list")
        q = "C++ & docs"
        result = self.client.get(url, {"q": q, "state": "active"})
        self.assertEqual(result.context["page_obj"].paginator.count, 32)
        self.assertEqual(len(result.context["page_obj"].object_list), 30)
        from html.parser import HTMLParser
        class NextParser(HTMLParser):
            href = None
            def handle_starttag(self, tag, attrs):
                values = dict(attrs)
                if tag == "a" and "page=2" in values.get("href", ""):
                    self.href = values["href"]
        parser = NextParser()
        parser.feed(result.content.decode())
        self.assertEqual(parse_qs(urlsplit(parser.href).query), {"q": [q], "state": ["active"], "page": ["2"]})
        self.assertEqual(self.client.get(url + parser.href).context["page_obj"].paginator.count, 32)
        self.assertEqual(self.client.get(url, {"state": "archived"}).context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"state": "unknown"}).context["page_obj"].paginator.count, 33)
        self.assertContains(self.client.get(url, {"q": "missing"}), "No matching results.")

    def test_habit_and_project_filters_and_bounded_latest_entry(self):
        active = Habit.objects.create(name="Write", slug="write")
        Habit.objects.create(name="Read", slug="read", is_active=False)
        for offset in range(10):
            HabitEntry.objects.create(habit=active, date=date(2026, 9, 10) - timedelta(days=offset), value=offset)
        response = self.client.get(reverse("habits:list"), {"state": "active", "q": "Write"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertEqual(len(response.context["habits"][0].latest_entries), 1)
        self.assertEqual(response.context["habits"][0].latest_entries[0].value, 0)
        ProjectSnapshot.objects.create(name="Tracked", slug="tracked", next_step="Ship feature")
        ProjectSnapshot.objects.create(name="Old", slug="old", is_active=False, next_step="Ship feature")
        response = self.client.get(reverse("projects_overview:list"), {"q": "Ship feature", "state": "untracked"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertEqual(response.context["projects"][0].slug, "old")

    def test_anonymous_cannot_open_private_collections_or_see_today(self):
        Habit.objects.create(name="PrivateMarker", slug="private")
        self.client.logout()
        with patch("dashboard.selectors.get_ecosystem_service_panel", return_value=None):
            response = self.client.get(reverse("dashboard:home"))
        self.assertNotContains(response, "PrivateMarker")
        self.assertNotContains(response, 'id="daily-progress"')
        for path in ("goals:list", "habits:list", "projects_overview:list", "dashboard:weekly"):
            self.assertEqual(self.client.get(reverse(path), {"q": "PrivateMarker"}).status_code, 302)
