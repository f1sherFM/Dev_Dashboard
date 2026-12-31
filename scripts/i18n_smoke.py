"""Real Chromium bilingual routes, language persistence and native/HTMX writes."""
import argparse
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_smoke import local_site
from workbench_smoke import route_local, assert_shell, assert_touch_targets


FIXTURE = (
    "from django.utils import timezone; from habits.models import HabitEntry; "
    "from goals.models import Goal; from projects_overview.models import ProjectSnapshot; "
    "from reviews.models import DailyReview; "
    "today=timezone.localdate(); "
    "Habit.objects.filter(slug='one').update(name='Read technical docs',target_count=10,unit='times'); "
    "HabitEntry.objects.create(habit=Habit.objects.get(slug='one'),date=today,value=2,note='Keep user text'); "
    "Habit.objects.filter(slug='two').update(name='Code practice'); "
    "Goal.objects.create(title='Practice C++ & docs',slug='cpp',type='career',priority='high',deadline=today); "
    "ProjectSnapshot.objects.create(name='NANDE',slug='nande',status='on_hold'); "
    "DailyReview.objects.create(date=today,mood='good',energy_level=6,focus_score=7,overall_score=7)"
)

ROUTES = [
    ("/", "Сегодняшние привычки", "Today's habits"),
    ("/dashboard/weekly/", "Ритм недели", "Daily rhythm"),
    ("/goals/", "Поиск целей", "Search goals"),
    ("/goals/create/", "Создать цель", "Create Goal"),
    ("/goals/cpp/", "Изменить цель", "Edit goal"),
    ("/habits/", "Поиск привычек", "Search habits"),
    ("/habits/create/", "Создать привычку", "Create Habit"),
    ("/habits/one/", "Текущее значение:", "Current value:"),
    ("/reviews/", "Подведите итоги", "Reflect, then"),
    ("/reviews/history/", "История итогов", "Review history"),
    ("/reviews/weekly-reflection/", "Сохранить итоги недели", "Save weekly reflection"),
    ("/projects/", "Поиск проектов", "Search projects"),
    ("/projects/nande/", "Изменить проект", "Edit project"),
    ("/accounts/profile/", "Профиль", "Profile"),
]


def assert_lang(page, language):
    expect(page.locator("html")).to_have_attribute("lang", language)
    expect(page.locator(f'.ecosystem-switcher__language button[value="{language}"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    for link in page.locator(".ecosystem-switcher__app").all():
        assert parse_qs(urlsplit(link.get_attribute("href")).query)["lang"] == [language]
    assert_shell(page)
    buttons = page.locator(".ecosystem-switcher__language button")
    expect(buttons).to_have_count(2)
    for button in buttons.all():
        expect(button).to_be_visible()
    assert_touch_targets(page, ".ecosystem-switcher__language button", width=True)


def select_lang(page, language):
    # The native POST redirects even when choosing the already-active locale.
    # Wait for the new document, not a matching attribute on the old page.
    with page.expect_navigation(wait_until="load"):
        page.locator(f'.ecosystem-switcher__language button[value="{language}"]').click()
    assert_lang(page, language)


def run(htmx, executable=None, screenshots=None):
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    total = 0
    with local_site(FIXTURE) as (host, password), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable)
        try:
            for width in (320, 1440):
                # Native UI switch on both viewport categories; JS disabled is a
                # mandatory workflow test below. No separate browser sessions for
                # each language, to prove persistence/return switching.
                context = browser.new_context(viewport={"width": width, "height": 900}, locale="en-US")
                route_local(context, host, htmx)
                page = context.new_page()
                page.goto(host + "/")
                select_lang(page, "ru")
                expect(page.get_by_role("heading", name="Проведите день с пользой.")).to_be_visible()
                expect(page.get_by_text("Read technical docs")).to_have_count(0)
                page.goto(host + "/accounts/login/")
                assert_lang(page, "ru")
                page.locator("[name=username]").fill("tester")
                page.locator("[name=password]").fill(password)
                page.get_by_role("button", name="Войти", exact=True).click()
                for lang, column in (("ru", 1), ("en", 2)):
                    select_lang(page, lang)
                    for route in ROUTES:
                        page.goto(host + route[0])
                        assert_lang(page, lang)
                        expect(page.locator("main")).to_contain_text(route[column])
                        total += 1
                        if screenshots and route[0] in ("/", "/dashboard/weekly/", "/reviews/", "/goals/"):
                            stem = route[0].strip("/").replace("/", "-") or "today"
                            page.screenshot(path=screenshots / f"dd-{stem}-{lang}-{width}.png", full_page=True)
                context.close()

            # Real workflow in RU with HTMX, then without JS and switching on a
            # filtered page carrying an explicit prior language override.
            for js in (True, False):
                context = browser.new_context(
                    viewport={"width": 390, "height": 900}, java_script_enabled=js, locale="ru-RU"
                )
                route_local(context, host, htmx)
                page = context.new_page()
                page.goto(host + "/accounts/login/?lang=ru")
                page.locator("[name=username]").fill("tester")
                page.locator("[name=password]").fill(password)
                page.get_by_role("button", name="Войти", exact=True).click()
                page.goto(host + "/habits/one/")
                assert_lang(page, "ru")
                if js:
                    page.wait_for_function("window.htmx?.version === '2.0.4'")
                expect(page.locator("[name=note]")).to_have_value("Keep user text")
                value = "5" if js else "10"
                page.locator("[name=value]").fill(value)
                page.get_by_role("button", name="Сохранить запись").click()
                expect(page.locator("#habit-log-block")).to_contain_text(f"Текущее значение: {value}")
                expect(page.locator("[name=note]")).to_have_value("Keep user text")
                page.goto(host + "/goals/?q=Practice&lang=ru")
                assert_lang(page, "ru")
                expect(page.locator(".result-count")).to_contain_text("1 цель")
                select_lang(page, "en")
                assert parse_qs(urlsplit(page.url).query) == {"q": ["Practice"]}
                expect(page.locator(".result-count")).to_contain_text("1 goal")
                expect(page.get_by_role("heading", name="Practice C++ & docs")).to_be_visible()
                page.goto(host + "/reviews/")
                assert_lang(page, "en")
                context.close()
            print(f"PASS: {total} bilingual route/viewport cases, both guest/login, language persistence, real HTMX and native form writes.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("htmx", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.htmx.resolve(), args.chromium, args.screenshots)
