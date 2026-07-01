from django.test import SimpleTestCase, TestCase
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

        response = self.client.get(reverse("ecosystem-summary"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["service"], "dev_dashboard")
        self.assertEqual(payload["status"], "ok")
        self.assertIn({"label": "Active goals", "value": 1}, payload["metrics"])
        self.assertIn({"label": "Active habits", "value": 1}, payload["metrics"])
        self.assertEqual(payload["recent_items"][0]["label"], "NANDE")
