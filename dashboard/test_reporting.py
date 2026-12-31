from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import resolve, reverse
from django.utils import timezone
from django.utils.translation import override

from core.report_dates import FIRST_WEEK, LAST_WEEK
from core.views import build_ecosystem_summary
from dashboard.selectors import get_daily_widgets, get_weekly_summary
from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview


class ReportingTests(TestCase):
    today = date(2026, 1, 11)  # Sunday

    def habit(self, key):
        return Habit.objects.create(name=key, slug=key)

    def test_week_uses_period_and_keeps_archived_activity(self):
        habit = self.habit("read")
        monday = self.today - timedelta(days=6)
        for day in [monday - timedelta(days=1), monday, self.today + timedelta(days=1)]:
            HabitEntry.objects.create(habit=habit, date=day, value=1)
        for active in (True, False):
            Habit.objects.filter(pk=habit.pk).update(is_active=active)
            summary = get_weekly_summary(self.today)
            self.assertEqual(summary["total_weekly_habit_completions"], 1)
            self.assertEqual(summary["habits"][0].last_completed_date, monday)

    def test_urgent_candidates_selected_before_previews(self):
        for i in range(6):
            Goal.objects.create(title=str(i), slug=str(i), status="active")
            ProjectSnapshot.objects.create(name=str(i), slug=str(i), next_step="Known")
        Goal.objects.create(title="Dated", slug="due", status="active", deadline=self.today)
        ProjectSnapshot.objects.create(name="Z-later", slug="later", next_step="")
        cases = {
            "en": (
                "Dated is the nearest active goal with a deadline.",
                "Z-later is active but missing a clear next step.",
            ),
            "ru": (
                "Ближайшая по сроку активная цель — «Dated».",
                "Проект «Z-later» активен, но следующий шаг не задан.",
            ),
        }
        for language, expected in cases.items():
            with self.subTest(language=language), override(language):
                context = get_daily_widgets(today=self.today)
                messages = [item["description"] for item in context["attention_items"]]
                self.assertIn(expected[0], messages)
                self.assertIn(expected[1], messages)

    def test_summary_does_not_count_an_inactive_habit_as_logged(self):
        habit = self.habit("read")
        HabitEntry.objects.create(habit=habit, date=timezone.localdate(), value=1)
        for active in (True, False):
            Habit.objects.filter(pk=habit.pk).update(is_active=active)
            values = {item["label"]: item["value"] for item in build_ecosystem_summary()["metrics"]}
            self.assertEqual((values["Active habits"], values["Habits logged today"]), (int(active), int(active)))

    def test_home_and_weekly_queries_do_not_scale_with_habit_count(self):
        budgets = []
        for i in range(21):
            habit = self.habit(f"h{i}")
            for offset, value in [(0, 3), (1, 2), (2, 0), (3, 1), (-1, 2)]:
                HabitEntry.objects.create(habit=habit, date=self.today - timedelta(days=offset), value=value)
            if i not in (0, 20):
                continue
            with CaptureQueriesContext(connection) as home:
                context = get_daily_widgets(today=self.today)
                list(context["top_active_goals"])
                list(context["active_projects"])
                self.assertEqual(len(context["today_habits"]), i + 1)
                for row in context["today_habits"]:
                    self.assertEqual(row.progress, {"current_streak": 2, "last_completed_date": self.today,
                                                    "weekly_completion_count": 3})
            with CaptureQueriesContext(connection) as weekly:
                summary = get_weekly_summary(self.today)
                self.assertEqual(summary["total_weekly_habit_completions"], 3 * (i + 1))
            budgets.append((len(home), len(weekly)))
        self.assertEqual(budgets[0], budgets[1])
        self.assertLessEqual(budgets[0][0], 10)
        self.assertLessEqual(budgets[0][1], 6)


class WebWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="owner")

    def setUp(self):
        self.client.force_login(self.owner)

    def test_create_urls_and_legacy_slug_users_in_all_domains(self):
        cases = [
            ("goals", Goal, "goal", "title", dict(type="career", status="active", priority="high")),
            ("habits", Habit, "habit", "name", dict(frequency="daily", target_count=1, unit="hours", is_active=True)),
            ("projects_overview", ProjectSnapshot, "project", "name", dict(status="active", is_active=True)),
        ]
        for namespace, model, key, field, data in cases:
            with self.subTest(namespace=namespace):
                create = reverse(f"{namespace}:create")
                legacy = model.objects.create(slug="create", **{field: "Legacy"})
                detail = reverse(f"{namespace}:detail", args=[legacy.slug])
                self.assertEqual(detail, reverse(f"{namespace}:detail", kwargs={"slug": "create"}))
                self.assertEqual(self.client.get(detail).context[key].pk, legacy.pk)
                self.assertEqual(resolve(create).url_name, "create")
                seen = set()
                for name in ("Create", "x" * 255, "x" * 255, "Кириллица", "Кириллица"):
                    response = self.client.post(create, {field: name, **data})
                    self.assertEqual(response.status_code, 302)
                    target = response.url
                    self.assertNotEqual(target, create)
                    self.assertNotIn(target, seen)
                    seen.add(target)
                    obj = self.client.get(target).context[key]
                    self.assertEqual(getattr(obj, field), name)
                    self.assertLessEqual(len(obj.slug), 255)

    def test_dates_are_strict_and_week_edges_navigate_without_overflow(self):
        for raw in ("not-a-date", "2026-02-31", "20260111", "9999-12-31"):
            for endpoint in ("dashboard:weekly", "reviews:weekly-reflection"):
                self.assertEqual(self.client.get(reverse(endpoint), {"date": raw}).status_code, 404)
        for raw in ("not-a-date", "2026-02-31", "20260111"):
            self.assertEqual(self.client.get(f"/reviews/{raw}/").status_code, 404)
        for week, unavailable in [(FIRST_WEEK, "previous_week_url"), (LAST_WEEK, "next_week_url")]:
            result = self.client.get(reverse("dashboard:weekly"), {"date": week.isoformat()})
            self.assertEqual(result.status_code, 200)
            self.assertIsNone(result.context[unavailable])

    def test_scores_blank_invalid_and_limits(self):
        data = {"date": timezone.localdate().isoformat(), "mood": "good", "energy_level": 5,
                "focus_score": 5, "overall_score": 5}
        for field in ("energy_level", "focus_score", "overall_score"):
            for bad in ("", "seven", 0, 11):
                result = self.client.post("/reviews/", {**data, field: bad}, HTTP_HX_REQUEST="true")
                self.assertEqual(result.status_code, 200)
                self.assertIn(field, result.context["form"].errors)
                self.assertFalse(DailyReview.objects.exists())
        for good in (1, 10):
            result = self.client.post("/reviews/", {**data, "focus_score": good}, HTTP_HX_REQUEST="true")
            self.assertContains(result, 'id="today-review-block"', count=1)
            self.assertEqual(DailyReview.objects.get().focus_score, good)

    def test_invalid_login_errors_are_visible_and_generic(self):
        self.client.logout()
        result = self.client.post(reverse("accounts:login"), {"username": "not-an-owner", "password": "nope"})
        self.assertContains(result, result.context["form"].non_field_errors()[0])
        self.assertNotContains(result, "account does not exist")

    @patch("dashboard.selectors.urlopen", side_effect=AssertionError("unexpected network call"))
    def test_dashboard_and_detail_habit_forms_recover_with_or_without_htmx(self, transport):
        habit = Habit.objects.create(name="Write", slug="write")
        url = reverse("habits:log-entry", args=[habit.slug])
        good = {"date": timezone.localdate().isoformat(), "value": "3", "note": "good"}
        home = self.client.get(reverse("habits:detail", args=[habit.slug]))
        self.assertContains(home, f'action="{url}"')
        for source in ("dashboard", "detail"):
            with self.subTest(source=source):
                payload = {**good, "source": source}
                result = self.client.post(url, {**payload, "value": "bad"}, HTTP_HX_REQUEST="true")
                self.assertContains(result, "Enter a whole number.")
                result = self.client.post(url, payload, HTTP_HX_REQUEST="true")
                self.assertEqual(HabitEntry.objects.get().value, 3)
                if source == "dashboard":
                    self.assertContains(result, "100%")
                    self.assertNotContains(result, "Log today's habits")
                    self.assertContains(result, 'hx-swap-oob="outerHTML"', count=2)
                else:
                    self.assertContains(result, 'id="habit-log-block"', count=1)
                    self.assertContains(result, 'Current value: 3')
                response = self.client.post(url, {**payload, "value": "4"})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(HabitEntry.objects.get().value, 4)
                HabitEntry.objects.all().delete()
        transport.assert_not_called()
