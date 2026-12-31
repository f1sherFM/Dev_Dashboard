"""Regression coverage for RU/EN and presentation-only translations."""

from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import override

from core.nande_i18n import url_with_language
from dashboard.presentation import localized_service_panel
from dashboard.selectors import get_daily_widgets
from goals.models import Goal
from habits.models import Habit, HabitEntry
from projects_overview.models import ProjectSnapshot
from reviews.models import DailyReview


@override_settings(
    NANDE_OWNER_USERNAME="owner",
    NANDE_SUMMARY_TOKEN="fixture-only",
    ECOSYSTEM_HEALTH_URLS={},
    ECOSYSTEM_READINESS_URLS={},
    ECOSYSTEM_SUMMARY_URLS={},
)
class DashboardLocaleTests(TestCase):
    def setUp(self):
        # LocaleMiddleware activates the request language in the current thread,
        # including when the synchronous test client runs in the test's thread.
        # Isolate tests and restore the caller's locale even on assertion failure.
        self.enterContext(override("en"))

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="owner", password="fixture")
        cls.today = timezone.localdate()
        cls.habit = Habit.objects.create(
            name="Untranslated user habit", slug="habit", frequency="daily", target_count=5
        )
        HabitEntry.objects.create(habit=cls.habit, date=cls.today, value=2, note="User text")
        Habit.objects.create(name="Second habit", slug="second")
        cls.goal = Goal.objects.create(
            title="Untranslated user goal", slug="goal", type="career", priority="high", deadline=cls.today
        )
        cls.project = ProjectSnapshot.objects.create(name="Custom project", slug="project", status="on_hold")
        DailyReview.objects.create(
            date=cls.today, mood="low", energy_level=4, focus_score=5, overall_score=3
        )

    def test_guest_language_negotiation_and_switch_persistence(self):
        r = self.client.get("/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertContains(r, 'lang="ru"')
        self.assertContains(r, "Проведите день с пользой.")
        self.assertNotContains(r, "Make today count.")
        self.assertNotContains(r, "Untranslated user habit")
        r = self.client.get("/?lang=ru")
        self.assertEqual(r.cookies[settings.LANGUAGE_COOKIE_NAME].value, "ru")
        self.assertContains(r, "Язык интерфейса")
        self.assertContains(r, "?lang=ru")
        self.assertContains(self.client.get("/accounts/login/"), "Войти")
        switched = self.client.post(
            reverse("nande-set-language"), {"language": "en", "next": "/?q=C%2B%2B&lang=ru"}
        )
        self.assertEqual(switched.status_code, 302)
        self.assertEqual(parse_qs(urlsplit(switched.url).query), {"q": ["C++"]})
        self.assertEqual(switched.cookies[settings.LANGUAGE_COOKIE_NAME].value, "en")
        self.assertContains(self.client.get("/"), "Make today count.")
        self.assertContains(self.client.get("/"), 'lang="en"')
        self.assertNotContains(self.client.get("/"), "Проведите день с пользой.")

    def test_independent_requests_negotiate_language_without_worker_state_bleed(self):
        russian = Client()
        english = Client()
        self.assertContains(russian.get("/?lang=ru"), 'lang="ru"')
        self.assertContains(english.get("/"), 'lang="en"')
        self.assertContains(russian.get("/"), "Проведите день с пользой.")
        self.assertContains(english.get("/", HTTP_ACCEPT_LANGUAGE="en"), "Make today count.")
        self.assertContains(Client().get("/", HTTP_ACCEPT_LANGUAGE="ru"), 'lang="ru"')
        self.assertContains(Client().get("/"), 'lang="en"')

    def test_language_switch_is_csrf_protected_and_local_only(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get(reverse("nande-set-language")).status_code, 405)
        self.assertEqual(client.post(reverse("nande-set-language"), {"language": "ru"}).status_code, 403)
        # GET renders the actual switch and its CSRF token for a native form.
        client.get("/")
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(reverse("nande-set-language"), {
            "language": "ru", "next": "https://evil.example/redirect", "csrfmiddlewaretoken": token,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/")
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "ru")
        invalid = client.post(reverse("nande-set-language"), {
            "language": "de", "next": "/", "csrfmiddlewaretoken": token,
        })
        self.assertEqual(invalid.status_code, 400)
        self.assertContains(invalid, "Неподдерживаемый язык.", status_code=400)

    def test_all_owner_route_families_russian_and_english(self):
        self.client.force_login(self.owner)
        iso = self.today.isoformat()
        paths = [
            ("/", "Сегодняшние привычки", "Today's habits"),
            (reverse("dashboard:weekly"), "Ритм недели", "Daily rhythm"),
            (reverse("goals:list"), "Поиск целей", "Search goals"),
            (reverse("goals:create"), "Создать цель", "Create Goal"),
            (reverse("goals:detail", args=[self.goal.slug]), "Изменить цель", "Edit goal"),
            (reverse("goals:edit", args=[self.goal.slug]), "Сохранить цель", "Save goal"),
            (reverse("habits:list"), "Поиск привычек", "Search habits"),
            (reverse("habits:create"), "Целевое количество", "Target count"),
            (reverse("habits:detail", args=[self.habit.slug]), "Текущее значение:", "Current value:"),
            (reverse("habits:edit", args=[self.habit.slug]), "Сохранить привычку", "Save habit"),
            (reverse("habits:log-entry", args=[self.habit.slug]), "Сохранить запись", "Save entry"),
            (reverse("reviews:today"), "Подведите итоги", "Reflect, then"),
            (reverse("reviews:history"), "История итогов", "Review history"),
            (reverse("reviews:detail", args=[iso]), "Оценка дня", "Overall"),
            (reverse("reviews:weekly-reflection"), "Сохранить итоги недели", "Save weekly reflection"),
            (reverse("projects_overview:list"), "Поиск проектов", "Search projects"),
            (reverse("projects_overview:create"), "Создать проект", "Create Project"),
            (reverse("projects_overview:detail", args=[self.project.slug]), "Изменить проект", "Edit project"),
            (reverse("projects_overview:edit", args=[self.project.slug]), "Сохранить проект", "Save project"),
            (reverse("accounts:profile"), "Профиль", "Profile"),
        ]
        for locale, index in (("ru", 1), ("en", 2)):
            self.client.get(f"/?lang={locale}")
            for path_data in paths:
                with self.subTest(locale=locale, path=path_data[0]):
                    r = self.client.get(path_data[0])
                    self.assertContains(r, path_data[index])
                    self.assertContains(r, f'lang="{locale}"')
                    self.assertContains(r, f'value="{locale}"')
        self.client.get("/?lang=ru")
        r = self.client.get(reverse("goals:edit", args=[self.goal.slug]))
        self.assertContains(r, f'value="{iso}"')
        self.assertContains(r, 'value="career" selected')
        self.assertContains(r, "Карьера")
        r = self.client.get(reverse("habits:detail", args=[self.habit.slug]))
        self.assertContains(r, "Untranslated user habit")
        self.assertContains(r, "User text")
        self.assertContains(r, "Частично · Записано сегодня")
        r = self.client.get(reverse("reviews:today"))
        self.assertContains(r, "Пониженное")
        self.assertContains(r, 'value="low" selected')

    def test_russian_htmx_validation_and_plurals(self):
        self.client.force_login(self.owner)
        self.client.get("/?lang=ru")
        iso = self.today.isoformat()
        url = reverse("habits:log-entry", args=[self.habit.slug])
        response = self.client.post(url, {
            "date": iso, "value": "invalid", "note": "Сохранить текст", "source": "dashboard"
        }, HTTP_HX_REQUEST="true")
        self.assertContains(response, "Введите целое число.")
        self.assertContains(response, "Сегодняшние привычки")
        response = self.client.post(url, {
            "date": iso, "value": 5, "note": "Сохранить текст", "source": "dashboard"
        }, HTTP_HX_REQUEST="true")
        self.assertContains(response, "Цель достигнута · Записано")
        self.assertContains(response, "Ещё 1 привычка без записи.")
        self.assertEqual(HabitEntry.objects.get(habit=self.habit).note, "Сохранить текст")
        for idx in range(4):
            Habit.objects.create(name=f"Extra {idx}", slug=f"extra-{idx}")
        with override("ru"):
            context = get_daily_widgets(today=self.today)
            self.assertIn("Ещё 5 привычек без записей.", [i["description"] for i in context["attention_items"]])
        response = self.client.post(reverse("reviews:today"), {
            "date": iso, "mood": "great", "energy_level": 5, "focus_score": 11, "overall_score": 5,
        }, HTTP_HX_REQUEST="true")
        self.assertContains(response, "Значение должно быть от 1 до 10.")

    def test_api_contract_remains_canonical_english_in_ru(self):
        self.client.get("/?lang=ru")
        url = reverse("ecosystem-summary")
        a = self.client.get(url, HTTP_AUTHORIZATION="Bearer fixture-only").json()
        b = self.client.get(url + "?lang=ru", HTTP_AUTHORIZATION="Bearer fixture-only", HTTP_ACCEPT_LANGUAGE="ru").json()
        a.pop("generated_at")
        b.pop("generated_at")
        self.assertEqual(a, b)
        self.assertIn({"label": "Active goals", "value": 1}, b["metrics"])
        self.assertIn("High priority goal", [i["detail"] for i in b["recent_items"]])
        self.assertEqual(self.client.get(reverse("healthz") + "?lang=ru").json(),
                         {"status": "ok", "service": "dev_dashboard"})

    def test_summary_adapter_only_translates_known_fields_and_safe_links(self):
        service = {
            "id": "knowledge_system", "label": "Knowledge", "url": "https://ks.example/",
            "role": "Thinking workspace", "description": "Structured notes, search, and knowledge workflows.",
            "live": {"label": "Online", "ok": True}, "ready": None,
            "summary": {
                "label": "Loaded", "ok": True, "detail": "ok",
                "metrics": [{"label": "Notes", "value": 2}, {"label": "Arbitrary metric", "value": 3}],
                "recent_items": [{"label": "Notes", "detail": "Hub", "url": "https://ks.example/n/?q=C%2B%2B#tag"}],
                "links": [{"label": "Search", "url": "https://ks.example/search/?q=abc&lang=en"},
                          {"label": "Custom link", "url": ""}],
            },
        }
        panel = {"services": [service], "healthy_count": 1, "total_count": 1}
        with override("ru"):
            result = localized_service_panel(panel)["services"][0]
        self.assertEqual(result["label"], "Знания")
        self.assertEqual(result["summary"]["metrics"][0]["label"], "Заметки")
        self.assertEqual(result["summary"]["metrics"][1]["label"], "Arbitrary metric")
        self.assertEqual(result["summary"]["recent_items"][0]["label"], "Notes")
        self.assertEqual(result["summary"]["recent_items"][0]["detail"], "Тематическая заметка")
        self.assertEqual(result["summary"]["recent_items"][0]["url"], "https://ks.example/n/?q=C%2B%2B&lang=ru#tag")
        self.assertEqual(result["summary"]["links"][0]["url"], "https://ks.example/search/?q=abc&lang=ru")
        self.assertEqual(result["summary"]["links"][1]["url"], "")
        self.assertEqual(panel["services"][0]["summary"]["links"][0]["url"], "https://ks.example/search/?q=abc&lang=en")
        self.assertEqual(url_with_language("https://kb.example/?x=1#title", "en"), "https://kb.example/?x=1&lang=en#title")
