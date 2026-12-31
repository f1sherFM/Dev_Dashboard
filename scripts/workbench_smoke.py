"""Browser acceptance for the NANDE Workbench, with only disposable data."""
import argparse
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from browser_smoke import local_site


FIXTURE = (
    "from django.utils import timezone; from datetime import timedelta; "
    "from habits.models import HabitEntry; from goals.models import Goal; "
    "from projects_overview.models import ProjectSnapshot; from reviews.models import DailyReview; "
    "today=timezone.localdate(); "
    "Habit.objects.filter(slug='one').update(name='Read technical docs',target_count=30,unit='minutes'); "
    "Habit.objects.filter(slug='two').update(name='Daily code practice',target_count=45,unit='minutes'); "
    "Habit.objects.filter(slug='three').update(name='Stretch break',target_count=2,unit='times'); "
    "Habit.objects.create(name='Write notes',slug='notes',target_count=2); "
    "HabitEntry.objects.create(habit=Habit.objects.get(slug='one'),date=today,value=15,note='Keep the note'); "
    "HabitEntry.objects.create(habit=Habit.objects.get(slug='two'),date=today,value=0); "
    "HabitEntry.objects.create(habit=Habit.objects.get(slug='notes'),date=today,value=2); "
    "HabitEntry.objects.create(habit=Habit.objects.get(slug='one'),date=today-timedelta(days=1),value=30); "
    "Goal.objects.create(title='Ship NANDE Workbench',slug='ship',type='career',priority='high',deadline=today,description='Deliver an accessible daily workspace.'); "
    "Goal.objects.create(title='Practice C++ & algorithms',slug='cpp',type='learning',deadline=today+timedelta(days=7)); "
    "Goal.objects.create(title='Long-title-' + 'X'*180,slug='long-title',type='personal',is_archived=True); "
    "ProjectSnapshot.objects.create(name='NANDE',slug='nande',current_focus='Shared design and daily workflow',next_step=''); "
    "ProjectSnapshot.objects.create(name='Open-source contributions',slug='oss',current_focus='Regression tests',next_step='Review the next candidate'); "
    "DailyReview.objects.create(date=today-timedelta(days=1),mood='good',energy_level=6,focus_score=7,overall_score=7)"
)


def route_local(context, host, htmx):
    def route_handler(route):
        if route.request.url == "https://unpkg.com/htmx.org@2.0.4":
            route.fulfill(path=htmx, content_type="application/javascript")
        elif urlsplit(route.request.url).netloc == urlsplit(host).netloc:
            route.continue_()
        else:
            route.abort()
    context.route("**/*", route_handler)


def assert_shell(page):
    # DOM assertions can succeed before render-blocking CSS has arrived after a
    # native form redirect. Measure only a fully loaded, styled document.
    page.wait_for_load_state("load")
    styles = page.evaluate("""() => [...document.querySelectorAll('link[rel=stylesheet]')]
        .map(el => ({url: new URL(el.href).pathname, loaded: !!el.sheet}))""")
    assert all(any(style["url"].endswith(path) and style["loaded"] for style in styles)
               for path in ("/css/base.css", "/css/nande.css")), (page.url, styles)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.url
    expect(page.locator(".ecosystem-switcher__app")).to_have_count(4)
    expect(page.locator(".ecosystem-switcher__app[aria-current=page]")).to_have_count(1)
    assert page.locator("main#main-content").count() == 1
    assert_touch_targets(page, ".ecosystem-switcher__app,.button")


def assert_touch_targets(page, selector, *, width=False):
    sizes = page.locator(selector).evaluate_all("""elements => elements
        .filter(el => el.getClientRects().length).map(el => {
            const rect = el.getBoundingClientRect();
            return {text: el.textContent.trim(), width: rect.width, height: rect.height,
                    cssMinHeight: getComputedStyle(el).minHeight};
        })""")
    offenders = [size for size in sizes if size["height"] < 43.9 or (width and size["width"] < 43.9)]
    assert not offenders, (page.url, selector, offenders)


def login(page, host, password):
    page.goto(host + "/accounts/login/")
    page.locator("[name=username]").fill("tester")
    page.locator("[name=password]").fill(password)
    page.get_by_role("button", name="Login").click()


def run(htmx, executable=None, screenshots=None):
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    with local_site(FIXTURE) as (host, password), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable)
        try:
            for width in (320, 390, 768, 1440):
                context = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
                route_local(context, host, htmx)
                page = context.new_page()
                page.goto(host + "/")
                expect(page.get_by_role("heading", name="Make today count.")).to_be_visible()
                expect(page.get_by_text("Read technical docs")).to_have_count(0)
                assert_shell(page)
                page.keyboard.press("Tab")
                expect(page.locator(".nande-skip-link")).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("main")).to_be_focused()
                if screenshots and width == 1440:
                    page.screenshot(path=screenshots / "guest-1440.png")
                login(page, host, password)
                for path, name in (("/", "today"), ("/dashboard/weekly/", "weekly"), ("/goals/", "goals"),
                                   ("/habits/", "habits"), ("/reviews/", "review"), ("/projects/", "projects"),
                                   ("/habits/one/", "habit-detail")):
                    page.goto(host + path)
                    assert_shell(page)
                    if screenshots and width in (390, 1440) and name in ("today", "weekly", "review", "goals"):
                        page.screenshot(path=screenshots / f"{name}-{width}.png", full_page=True)
                context.close()

            for js in (True, False):
                context = browser.new_context(viewport={"width": 390, "height": 820}, java_script_enabled=js)
                route_local(context, host, htmx)
                page = context.new_page()
                login(page, host, password)
                page.goto(host + "/")
                if js:
                    page.wait_for_function("window.htmx?.version === '2.0.4'")
                    expect(page.get_by_text("Partial · logged", exact=True)).to_be_visible()
                    expect(page.get_by_text("Logged · no positive progress", exact=True)).to_be_visible()
                    expect(page.get_by_text("Target reached · logged", exact=True)).to_be_visible()
                    page.get_by_role("button", name="Log target for Stretch break").click()
                    expect(page.get_by_role("link", name="Edit entry for Stretch break")).to_be_visible()
                page.get_by_role("link", name="Edit entry for Read technical docs").click()
                expect(page.locator("[name=note]")).to_have_value("Keep the note")
                page.locator("[name=value]").fill("25" if js else "30")
                page.get_by_role("button", name="Save entry").click()
                expect(page.locator("#habit-log-block")).to_contain_text("Current value: " + ("25" if js else "30"))
                expect(page.locator("[name=note]")).to_have_value("Keep the note")
                page.goto(host + "/goals/")
                page.get_by_label("Search goals").fill("C++ & algorithms")
                page.get_by_role("button", name="Apply filters").click()
                expect(page.locator(".result-count")).to_contain_text("1 goal")
                expect(page.get_by_role("heading", name="Practice C++ & algorithms")).to_be_visible()
                page.goto(host + "/reviews/")
                page.locator("[name=mood]").select_option("good")
                for name in ("energy_level", "focus_score", "overall_score"):
                    page.locator(f"[name={name}]").fill("6")
                current_date = date.fromisoformat(page.locator("[name=date]").input_value())
                prior_day = current_date - timedelta(days=2)
                page.locator("[name=date]").fill(prior_day.isoformat())
                page.get_by_role("button", name="Save review").click()
                expect(page.locator("#today-review-block")).to_contain_text("Editing a different day")
                expect(page.locator("[name=date]")).to_have_value(prior_day.isoformat())
                expect(page.locator("[role=status]").filter(has_text="Saved review for")).to_be_visible()
                context.close()
            print("Passed: guest/owner shell, 4 viewport sizes × 8 pages; keyboard skip; touch targets; HTMX + native correction, filters, past review.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("htmx", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.htmx.resolve(), args.chromium, args.screenshots)
