from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from goals.models import Goal
from habits.models import Habit
from projects_overview.models import ProjectSnapshot


class HealthCheckTests(SimpleTestCase):
    def test_healthz_returns_ok(self):
        response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "dev_dashboard"})


class EcosystemSummaryTests(TestCase):
    @override_settings(NANDE_SUMMARY_TOKEN="fixture-private-summary")
    def test_summary_returns_product_metrics_and_recent_items(self):
        Goal.objects.create(
            title="Ship ecosystem",
            slug="ship-ecosystem",
            description="",
            type="career",
            status="active",
            priority="high",
        )
        Habit.objects.create(
            name="Review notes",
            slug="review-notes",
            description="",
            frequency="daily",
            target_count=1,
            unit="times",
        )
        ProjectSnapshot.objects.create(
            name="NANDE",
            slug="nande",
            description="",
            status="active",
            is_active=True,
        )

        response = self.client.get(reverse("ecosystem-summary"), HTTP_AUTHORIZATION="Bearer fixture-private-summary")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(payload["service"], "dev_dashboard")
        self.assertEqual(payload["status"], "ok")
        self.assertIn({"label": "Active goals", "value": 1}, payload["metrics"])
        self.assertIn({"label": "Active habits", "value": 1}, payload["metrics"])
        self.assertEqual(payload["recent_items"][0]["label"], "NANDE")


    @override_settings(NANDE_SUMMARY_TOKEN="fixture-private-summary")
    def test_private_summary_requires_bearer_even_with_a_browser_session(self):
        from django.contrib.auth.models import User

        self.client.force_login(User.objects.create_user(username="owner"))
        for authorization in ("", "Bearer wrong", "Basic fixture-private-summary"):
            response = self.client.get(reverse("ecosystem-summary"), HTTP_AUTHORIZATION=authorization)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), {"status": "error"})
            self.assertIn("no-store", response.headers["Cache-Control"])

    @override_settings(NANDE_SUMMARY_TOKEN="")
    def test_unconfigured_summary_is_closed(self):
        response = self.client.get(reverse("ecosystem-summary"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"status": "error"})
        self.assertIn("no-store", response.headers["Cache-Control"])


@override_settings(NANDE_OWNER_USERNAME="owner")
class AdminInvariantTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User

        self.client.force_login(User.objects.create_superuser(username="owner", password="fixture"))

    def test_admin_creation_and_detail_urls_work_across_domains(self):
        configs = (
            (Goal, "goals", "title", {"type": "career", "status": "active", "priority": "high"}),
            (Habit, "habits", "name", {"frequency": "daily", "target_count": 1, "unit": "times", "is_active": True}),
            (ProjectSnapshot, "projects_overview", "name", {"status": "active", "is_active": True}),
        )
        for model, namespace, label, params in configs:
            with self.subTest(model=model.__name__):
                admin_path = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_add")
                for name in ("Create", "Create", "A" * 255, "A" * 255):
                    response = self.client.post(admin_path, {label: name, **params})
                    self.assertEqual(response.status_code, 302)
                records = list(model.objects.all())
                self.assertEqual(len(records), 4)
                self.assertEqual(len({obj.slug for obj in records}), 4)
                self.assertEqual(self.client.get(reverse(f"{namespace}:list")).status_code, 200)
                for obj in records:
                    self.assertTrue(obj.slug)
                    self.assertNotEqual(obj.slug, "create")
                    self.assertEqual(self.client.get(reverse(f"{namespace}:detail", kwargs={"slug": obj.slug})).status_code, 200)

    def test_admin_goal_status_updates_completion_timestamp_and_preserves_slug(self):
        p = {"title": "Synthetic goal", "type": "career", "status": "completed", "priority": "high"}
        self.assertEqual(self.client.post(reverse("admin:goals_goal_add"), p).status_code, 302)
        goal = Goal.objects.get()
        self.assertIsNotNone(goal.completed_at)
        timestamp, slug = goal.completed_at, goal.slug
        change_path = reverse("admin:goals_goal_change", args=[goal.pk])
        p["title"] = "Renamed goal"
        self.assertEqual(self.client.post(change_path, p).status_code, 302)
        goal.refresh_from_db()
        self.assertEqual(goal.completed_at, timestamp)
        self.assertEqual(goal.slug, slug)
        p["status"] = "active"
        self.assertEqual(self.client.post(change_path, p).status_code, 302)
        goal.refresh_from_db()
        self.assertIsNone(goal.completed_at)
        p["status"] = "completed"
        self.assertEqual(self.client.post(change_path, p).status_code, 302)
        goal.refresh_from_db()
        self.assertIsNotNone(goal.completed_at)

    def test_legacy_repair_preserves_valid_routes_and_unknown_dates(self):
        from django.apps import apps
        from django.db import connection
        from types import SimpleNamespace
        from importlib import import_module

        valid = Goal.objects.create(title="Valid", slug="valid", type="career", priority="high", status="active")
        bad = Goal.objects.create(title="Valid", slug="", type="career", priority="high", status="completed")
        habit = Habit.objects.create(name="Walk", slug="")
        project = ProjectSnapshot.objects.create(name="Project", slug="")
        for app in ("goals", "habits", "projects_overview"):
            module = import_module(f"{app}.migrations.0002_repair_admin_records")
            module.repair(apps, SimpleNamespace(connection=connection))
        for obj in (valid, bad, habit, project):
            obj.refresh_from_db()
            self.assertTrue(obj.slug)
        self.assertEqual(valid.slug, "valid")
        self.assertNotEqual(bad.slug, valid.slug)
        self.assertIsNone(bad.completed_at)


    def test_editing_legacy_completed_goal_does_not_invent_report_timestamp(self):
        goal = Goal.objects.create(
            title="Legacy goal", slug="legacy-goal", type="career",
            priority="high", status="completed", completed_at=None,
        )
        p = {"title": "Edited legacy goal", "type": "career", "status": "completed", "priority": "high"}
        paths = (
            reverse("admin:goals_goal_change", args=[goal.pk]),
            reverse("goals:edit", kwargs={"slug": goal.slug}),
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, p).status_code, 302)
                goal.refresh_from_db()
                self.assertIsNone(goal.completed_at)
                weekly = self.client.get(reverse("dashboard:weekly"))
                self.assertNotIn(goal, weekly.context["goals_completed_this_week"])

        # A genuine reopen and re-complete should record a new date.
        p["status"] = "active"
        self.assertEqual(self.client.post(paths[1], p).status_code, 302)
        goal.refresh_from_db()
        self.assertIsNone(goal.completed_at)
        p["status"] = "completed"
        self.assertEqual(self.client.post(paths[1], p).status_code, 302)
        goal.refresh_from_db()
        self.assertIsNotNone(goal.completed_at)
        weekly = self.client.get(reverse("dashboard:weekly"))
        self.assertIn(goal, weekly.context["goals_completed_this_week"])
