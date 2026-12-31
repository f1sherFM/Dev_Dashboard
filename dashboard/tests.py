from datetime import date
from datetime import datetime
from email.message import Message
import json
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from django.utils.translation import override

from dashboard.selectors import get_dashboard_context, get_ecosystem_service_panel, get_week_range, get_weekly_summary
from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview, WeeklyReflection


class FakeHealthResponse:
    def __init__(self, *, status=200, body=b'{"status":"ok"}', content_type="application/json"):
        self.status = status
        self.body = body
        self.offset = 0
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        return False

    def getcode(self):
        return self.status

    def read(self, _size=-1):
        start = self.offset
        self.offset = min(len(self.body), start + _size)
        return self.body[start:self.offset]


class EcosystemServicePanelTests(SimpleTestCase):
    apps = [
        {"id": "dev_dashboard", "label": "Home", "url": "http://home.local"},
        {"id": "knowledge_system", "label": "Knowledge", "url": "http://knowledge.local"},
        {"id": "knowledge_base", "label": "Base", "url": "http://base.local"},
        {"id": "team_task_manager", "label": "Tasks", "url": "http://tasks.local"},
    ]

    @override_settings(
        ECOSYSTEM_APPS=apps,
        ECOSYSTEM_CURRENT_SERVICE="dev_dashboard",
        ECOSYSTEM_HEALTH_TIMEOUT=2,
        ECOSYSTEM_HEALTH_URLS={
            "dev_dashboard": "http://home.local/healthz/",
            "knowledge_system": "http://knowledge.local/healthz/",
            "knowledge_base": "http://base.local/healthz/",
            "team_task_manager": "http://tasks.local/healthz/",
        },
        ECOSYSTEM_READINESS_URLS={"team_task_manager": "http://tasks.local/readyz/"},
        ECOSYSTEM_SUMMARY_TOKENS={"dev_dashboard": "dd-fixture", "knowledge_system": "ks-fixture"},
        ECOSYSTEM_SUMMARY_URLS={
            "dev_dashboard": "http://home.local/ecosystem/summary/",
            "knowledge_system": "http://knowledge.local/ecosystem/summary/",
            "knowledge_base": "http://base.local/ecosystem/summary/",
            "team_task_manager": "http://tasks.local/ecosystem/summary/",
        },
    )
    @patch("dashboard.selectors.urlopen")
    def test_service_panel_combines_live_readiness_and_current_app(self, mock_urlopen):
        def fake_urlopen(request, timeout):
            self.assertEqual(timeout, 2)
            url = request.full_url
            service = {
                "home.local": "dev_dashboard", "knowledge.local": "knowledge_system",
                "base.local": "knowledge_base", "tasks.local": "team_task_manager",
            }[urlsplit(url).hostname]
            if url == "http://base.local/healthz/":
                raise URLError("service unavailable")
            if url.endswith("/ecosystem/summary/"):
                token = {"dev_dashboard": "dd-fixture", "knowledge_system": "ks-fixture"}.get(service)
                self.assertEqual(request.get_header("Authorization"), f"Bearer {token}" if token else None)
                return FakeHealthResponse(body=json.dumps({
                    "status": "ok", "service": service,
                    "generated_at": "2026-04-09T00:00:00+00:00",
                    "metrics": [{"label": "Items", "value": 3}],
                    "recent_items": [{"label": "Recent item", "url": "/item/"}],
                    "links": [],
                }).encode())
            self.assertIsNone(request.get_header("Authorization"))
            return FakeHealthResponse()

        mock_urlopen.side_effect = fake_urlopen

        panel = get_ecosystem_service_panel(include_summaries=True)

        services = {service["id"]: service for service in panel["services"]}
        self.assertEqual(panel["total_count"], 4)
        self.assertEqual(panel["healthy_count"], 3)
        self.assertFalse(panel["all_healthy"])
        self.assertTrue(services["dev_dashboard"]["is_current"])
        self.assertEqual(services["dev_dashboard"]["live"]["label"], "Online")
        self.assertEqual(services["knowledge_base"]["live"]["label"], "Offline")
        self.assertEqual(services["team_task_manager"]["ready"]["label"], "Online")
        self.assertEqual(services["team_task_manager"]["ready"]["class"], "success")
        self.assertEqual(services["knowledge_system"]["summary"]["label"], "Loaded")
        self.assertEqual(services["knowledge_system"]["summary"]["metrics"][0]["value"], 3)
        self.assertEqual(
            services["knowledge_system"]["summary"]["recent_items"][0]["url"],
            "http://knowledge.local/item/",
        )


class DashboardSelectorTests(TestCase):
    def test_dashboard_context_contains_expected_aggregated_blocks(self):
        today = date(2026, 4, 9)
        Goal.objects.create(
            title="Primary goal",
            slug="primary-goal",
            description="",
            type="career",
            status="active",
            priority="high",
            is_archived=False,
        )
        Habit.objects.create(
            name="Write",
            slug="write",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )
        habit = Habit.objects.get(slug="write")
        HabitEntry.objects.create(habit=habit, date=today, value=1, note="")
        ProjectSnapshot.objects.create(
            name="Dev Dashboard",
            slug="dev-dashboard",
            description="",
            status="active",
            current_focus="Homepage",
            next_step="HTMX",
            is_active=True,
        )
        DailyReview.objects.create(
            date=today,
            mood="good",
            energy_level=8,
            focus_score=8,
            wins="Built selector",
            problems="",
            lessons="Keep calm",
            tomorrow_plan="Continue",
            overall_score=8,
        )

        context = get_dashboard_context(today=today, include_ecosystem=False)

        self.assertEqual(context["today_habits_count"], 1)
        self.assertEqual(context["completed_habits_count"], 1)
        self.assertIsNotNone(context["todays_review"])
        self.assertEqual(context["top_active_goals"].count(), 1)
        self.assertEqual(context["active_projects"].count(), 1)

    @override("en")
    def test_dashboard_context_includes_attention_items_for_open_daily_work(self):
        today = date(2026, 4, 9)
        Goal.objects.create(
            title="Near deadline",
            slug="near-deadline",
            description="",
            type="career",
            status="active",
            priority="high",
            deadline=today,
            is_archived=False,
        )
        Habit.objects.create(
            name="Review notes",
            slug="review-notes",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )
        ProjectSnapshot.objects.create(
            name="Shipping work",
            slug="shipping-work",
            description="",
            status="active",
            current_focus="Release polish",
            next_step="",
            is_active=True,
        )

        context = get_dashboard_context(today=today, include_ecosystem=False)

        titles = [item["title"] for item in context["attention_items"]]
        self.assertIn("Log today's habits", titles)
        self.assertIn("Finish today's review", titles)
        self.assertIn("Check goal deadlines", titles)
        self.assertIn("Set the next step", titles)

    def test_get_week_range_returns_monday_to_sunday(self):
        week_start, week_end = get_week_range(reference_date=date(2026, 4, 9))

        self.assertEqual(week_start, date(2026, 4, 6))
        self.assertEqual(week_end, date(2026, 4, 12))

    def test_get_weekly_summary_aggregates_cross_domain_data(self):
        reference_date = date(2026, 3, 12)
        habit_a = Habit.objects.create(
            name="Write",
            slug="write",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )
        habit_b = Habit.objects.create(
            name="Workout",
            slug="workout",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )
        HabitEntry.objects.create(habit=habit_a, date=date(2026, 3, 10), value=1, note="")
        HabitEntry.objects.create(habit=habit_a, date=date(2026, 3, 12), value=1, note="")
        HabitEntry.objects.create(habit=habit_b, date=date(2026, 3, 11), value=0, note="")

        Goal.objects.create(
            title="Active goal",
            slug="active-goal",
            description="",
            type="career",
            status="active",
            priority="high",
            deadline=date(2026, 3, 13),
            is_archived=False,
        )
        Goal.objects.create(
            title="Completed goal",
            slug="completed-goal",
            description="",
            type="career",
            status="completed",
            priority="medium",
            completed_at=timezone.make_aware(datetime(2026, 3, 11, 10, 0)),
            is_archived=False,
        )
        DailyReview.objects.create(
            date=date(2026, 3, 10),
            mood="good",
            energy_level=7,
            focus_score=8,
            wins="Good week",
            problems="",
            lessons="",
            tomorrow_plan="",
            overall_score=8,
        )
        DailyReview.objects.create(
            date=date(2026, 3, 12),
            mood="great",
            energy_level=9,
            focus_score=9,
            wins="Strong day",
            problems="",
            lessons="",
            tomorrow_plan="",
            overall_score=9,
        )
        ProjectSnapshot.objects.create(
            name="Active project",
            slug="active-project",
            description="",
            status="active",
            current_focus="Ship weekly summary",
            next_step="Polish page",
            last_updated=date(2026, 3, 12),
            is_active=True,
        )
        ProjectSnapshot.objects.create(
            name="Stale project",
            slug="stale-project",
            description="",
            status="paused",
            current_focus="Waiting",
            next_step="",
            last_updated=date(2026, 2, 20),
            is_active=True,
        )
        WeeklyReflection.objects.create(
            week_start_date=date(2026, 3, 9),
            wins="Kept momentum",
            problems="A few delays",
            lessons="Smaller scope wins",
            next_week_focus="Close open work",
        )

        summary = get_weekly_summary(reference_date=reference_date)

        self.assertEqual(summary["week_start"], date(2026, 3, 9))
        self.assertEqual(summary["week_end"], date(2026, 3, 15))
        self.assertEqual(summary["review_count"], 2)
        self.assertEqual(summary["review_dates"], [date(2026, 3, 10), date(2026, 3, 12)])
        self.assertEqual(summary["review_averages"]["overall_score_avg"], 8.5)
        habit_counts = {habit.slug: habit.weekly_completion_count for habit in summary["habits"]}
        self.assertEqual(habit_counts["write"], 2)
        self.assertEqual(habit_counts["workout"], 0)
        self.assertEqual(len(summary["habits_with_no_completions"]), 1)
        self.assertEqual(len(summary["habits_completed_multiple_times"]), 1)
        self.assertEqual(summary["goals_completed_this_week"].count(), 1)
        self.assertEqual(summary["goals_near_deadline"].count(), 1)
        self.assertEqual(summary["active_projects"].count(), 2)
        self.assertEqual(summary["stale_projects"].count(), 1)
        self.assertIsNotNone(summary["weekly_reflection"])
        self.assertEqual(summary["weekly_reflection"].week_start_date, date(2026, 3, 9))
        self.assertIn("date=2026-03-09", summary["weekly_reflection_url"])
        self.assertFalse(summary["is_current_week"])
        self.assertEqual(summary["week_label"], "past week")
        self.assertIn("date=2026-03-08", summary["previous_week_url"])
        self.assertIn("date=2026-03-16", summary["next_week_url"])


class DashboardHtmxFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="dashboarduser", password="pass12345")
        self.habit = Habit.objects.create(
            name="Inbox zero",
            slug="inbox-zero",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )
        self.client = Client()
        self.client.login(username="dashboarduser", password="pass12345")

    def test_dashboard_htmx_habit_log_refreshes_dashboard_widget(self):
        today = timezone.localdate()
        response = self.client.post(
            f"/habits/{self.habit.slug}/log/",
            {
                "date": today.isoformat(),
                "value": "1",
                "note": "",
                "source": "dashboard",
            },
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Today's habits")
        self.assertContains(response, "logged")
        self.assertEqual(HabitEntry.objects.filter(habit=self.habit, date=today).count(), 1)


class DashboardWeeklyPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="weeklyuser", password="pass12345")
        Habit.objects.create(
            name="Write",
            slug="write",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
            is_active=True,
        )

    def test_weekly_page_renders_for_authenticated_user(self):
        client = Client()
        client.login(username="weeklyuser", password="pass12345")

        response = client.get("/dashboard/weekly/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Weekly Summary")
        self.assertContains(response, "Habits")
        self.assertContains(response, "Reviews")
        self.assertContains(response, "Previous week")
        self.assertContains(response, "Next week")

    def test_weekly_page_accepts_date_query_parameter(self):
        client = Client()
        client.login(username="weeklyuser", password="pass12345")

        response = client.get("/dashboard/weekly/?date=2026-03-12")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "March 9, 2026")
        self.assertContains(response, "March 15, 2026")
        self.assertContains(response, "Back to current week")

    def test_weekly_page_shows_write_reflection_action_when_missing(self):
        client = Client()
        client.login(username="weeklyuser", password="pass12345")

        response = client.get("/dashboard/weekly/?date=2026-04-09")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Weekly reflection")
        self.assertContains(response, "Write weekly reflection")

    def test_weekly_page_shows_existing_reflection_and_edit_action(self):
        WeeklyReflection.objects.create(
            week_start_date=date(2026, 4, 6),
            wins="Strong shipping",
            problems="Low energy",
            lessons="Stay focused",
            next_week_focus="Close the last gaps",
        )
        client = Client()
        client.login(username="weeklyuser", password="pass12345")

        response = client.get("/dashboard/weekly/?date=2026-04-09")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit weekly reflection")
        self.assertContains(response, "Strong shipping")
        self.assertContains(response, "Close the last gaps")


@override_settings(
    NANDE_OWNER_USERNAME="owner",
    ECOSYSTEM_HEALTH_TIMEOUT=2,
    ECOSYSTEM_APPS=[
        {"id": "knowledge_system", "label": "Knowledge", "url": "http://knowledge.example"},
        {"id": "team_task_manager", "label": "Tasks", "url": "http://tasks.example"},
    ],
    ECOSYSTEM_HEALTH_URLS={
        "knowledge_system": "http://knowledge.example/health",
        "team_task_manager": "http://tasks.example/health",
    },
    ECOSYSTEM_READINESS_URLS={},
    ECOSYSTEM_SUMMARY_URLS={
        "knowledge_system": "http://knowledge.example/summary",
        "team_task_manager": "http://tasks.example/summary",
    },
    ECOSYSTEM_SUMMARY_TOKENS={"knowledge_system": "disposable-fixture"},
)
class EcosystemBoundaryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner")
        self.payload = {
            "status": "ok", "service": "knowledge_system",
            "generated_at": "2026-04-09T00:00:00+00:00",
            "metrics": [{"label": "Synthetic private metric", "value": 2}],
            "recent_items": [], "links": [],
        }

    def test_anonymous_home_only_performs_public_health_checks(self):
        with patch("dashboard.selectors.urlopen", side_effect=lambda *a, **k: FakeHealthResponse()) as transport:
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(transport.call_count, 2)
        for call in transport.call_args_list:
            request = call.args[0]
            self.assertTrue(request.full_url.endswith("/health"))
            self.assertIsNone(request.get_header("Authorization"))
        self.assertNotContains(response, "Synthetic private metric")

    def test_owner_home_isolates_failed_service_and_retains_valid_summary(self):
        self.client.force_login(self.owner)
        for bad_response in (
            FakeHealthResponse(body=b"<html>Login</html>", content_type="text/html"),
            FakeHealthResponse(body=b"[]"),
            FakeHealthResponse(body=b"{}"),
            FakeHealthResponse(body=b""),
            FakeHealthResponse(body=b"x" * 65537),
            FakeHealthResponse(body=b'{"status":"ok","metrics":null}'),
        ):
            with self.subTest(body=bad_response.body[:40]):
                def transport(request, timeout):
                    if request.full_url.endswith("/health"):
                        self.assertIsNone(request.get_header("Authorization"))
                        return FakeHealthResponse()
                    if urlsplit(request.full_url).hostname == "knowledge.example":
                        self.assertEqual(request.get_header("Authorization"), "Bearer disposable-fixture")
                        return FakeHealthResponse(body=json.dumps(self.payload).encode())
                    self.assertIsNone(request.get_header("Authorization"))
                    return bad_response

                with patch("dashboard.selectors.urlopen", side_effect=transport):
                    response = self.client.get("/")
                self.assertContains(response, "Synthetic private metric")
                self.assertIn("no-store", response.headers["Cache-Control"])
                services = {s["id"]: s for s in response.context["ecosystem_service_panel"]["services"]}
                self.assertEqual(services["team_task_manager"]["summary"]["label"], "Unavailable")
                self.assertEqual(services["team_task_manager"]["summary"]["metrics"], [])
                self.assertEqual(services["knowledge_system"]["summary"]["label"], "Loaded")

    def test_html_health_is_not_green(self):
        with patch("dashboard.selectors.urlopen", side_effect=lambda *a, **k: FakeHealthResponse(
            body=b"<html>Sign in</html>", content_type="text/html"
        )):
            response = self.client.get("/")
        self.assertEqual(response.context["ecosystem_service_panel"]["healthy_count"], 0)

    @override_settings(ECOSYSTEM_SUMMARY_TOKENS={})
    def test_private_service_without_token_is_not_contacted(self):
        self.client.force_login(self.owner)
        with patch("dashboard.selectors.urlopen", side_effect=lambda *a, **k: FakeHealthResponse()) as transport:
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Authorization required")
        self.assertNotIn("http://knowledge.example/summary", [
            call.args[0].full_url for call in transport.call_args_list
        ])


    def test_summary_authorization_failure_is_explained_without_upstream_data(self):
        self.client.force_login(self.owner)
        for status in (401, 403):
            with self.subTest(status=status):
                def transport(request, timeout):
                    if request.full_url == "http://knowledge.example/summary":
                        raise HTTPError(
                            request.full_url, status, "Authentication failed",
                            None, BytesIO(b"private-upstream-body"),
                        )
                    return FakeHealthResponse()

                with patch("dashboard.selectors.urlopen", side_effect=transport):
                    response = self.client.get("/")
                self.assertContains(response, "Authorization required")
                self.assertNotContains(response, "private-upstream-body")
                self.assertNotContains(response, "disposable-fixture")
                services = {s["id"]: s for s in response.context["ecosystem_service_panel"]["services"]}
                self.assertEqual(services["knowledge_system"]["summary"]["label"], "Unavailable")
                self.assertEqual(services["knowledge_system"]["summary"]["metrics"], [])

    def test_real_transport_does_not_follow_summary_redirect(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        seen = []

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                seen.append((self.path, self.headers.get("Authorization")))
                if self.path == "/summary":
                    self.send_response(302)
                    self.send_header("Location", "/login")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status":"ok"}')

        with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base = f"http://127.0.0.1:{server.server_address[1]}"
            try:
                with override_settings(
                    ECOSYSTEM_APPS=[{"id": "knowledge_system", "label": "Knowledge", "url": base}],
                    ECOSYSTEM_HEALTH_URLS={"knowledge_system": base + "/health"},
                    ECOSYSTEM_SUMMARY_URLS={"knowledge_system": base + "/summary"},
                    ECOSYSTEM_HEALTH_TIMEOUT=2,
                ):
                    self.client.force_login(self.owner)
                    response = self.client.get("/")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["ecosystem_service_panel"]["services"][0]["summary"]["label"], "Unavailable")
                self.assertCountEqual(seen, [
                    ("/health", None), ("/summary", "Bearer disposable-fixture"),
                ])
            finally:
                server.shutdown()
                worker.join()
