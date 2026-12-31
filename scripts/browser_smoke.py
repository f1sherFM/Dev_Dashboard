"""Exercise the actual HTMX DOM and plain HTML against a disposable SQLite server.

Run from the repo root after installing Playwright and its Chromium. Pass the
local htmx.org@2.0.4/dist/htmx.min.js path (no CDN or deployed services used).
"""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


@contextmanager
def local_site(extra_fixture=""):
    with tempfile.TemporaryDirectory() as tmp:
        password = secrets.token_urlsafe(24)
        env = {
            **os.environ, "DJANGO_ENV": "test", "DEBUG": "True", "ALLOWED_HOSTS": "127.0.0.1",
            "DATABASE_URL": f"sqlite:///{tmp}/test.sqlite3", "NANDE_OWNER_USERNAME": "tester",
            "FIXTURE_PASSWORD": password, "SESSION_COOKIE_SECURE": "False", "CSRF_COOKIE_SECURE": "False",
            "SECURE_SSL_REDIRECT": "False", "PYTHONUNBUFFERED": "1",
            **{name: "" for name in (
                "DEV_DASHBOARD_HEALTH_URL", "KNOWLEDGE_SYSTEM_HEALTH_URL", "KNOWLEDGE_BASE_HEALTH_URL",
                "TASK_MANAGER_HEALTH_URL", "TASK_MANAGER_READINESS_URL", "DEV_DASHBOARD_SUMMARY_URL",
                "KNOWLEDGE_SYSTEM_SUMMARY_URL", "KNOWLEDGE_BASE_SUMMARY_URL", "TASK_MANAGER_SUMMARY_URL",
            )},
        }
        manage = [sys.executable, "manage.py"]
        subprocess.run(manage + ["migrate", "--noinput"], env=env, check=True, stdout=subprocess.DEVNULL)
        fixture = ("import os; from django.contrib.auth.models import User; from habits.models import Habit; "
                   "User.objects.create_user(username='tester',password=os.environ['FIXTURE_PASSWORD']); "
                   "[Habit.objects.create(name=key,slug=key) for key in ('one','two','three')]")
        if extra_fixture:
            fixture += "; " + extra_fixture
        subprocess.run(manage + ["shell", "-c", fixture], env=env, check=True, stdout=subprocess.DEVNULL)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        host = f"http://127.0.0.1:{port}"
        with subprocess.Popen(manage + ["runserver", f"127.0.0.1:{port}", "--noreload"], env=env) as server:
            try:
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        raise RuntimeError("The disposable test server stopped.")
                    try:
                        with urlopen(host + "/healthz/", timeout=1):
                            break
                    except URLError:
                        time.sleep(.1)
                else:
                    raise RuntimeError("The disposable test server did not start.")
                yield host, password
            finally:
                server.terminate()
                server.wait(timeout=10)


def run(htmx, executable=None):
    with local_site() as (host, password), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable)
        try:
            for js in (True, False):
                context = browser.new_context(java_script_enabled=js)
                page = context.new_page()

                def local_only(route):
                    if route.request.url == "https://unpkg.com/htmx.org@2.0.4":
                        route.fulfill(path=htmx, content_type="application/javascript")
                    elif urlsplit(route.request.url).netloc == urlsplit(host).netloc:
                        route.continue_()
                    else:
                        route.abort()

                context.route("**/*", local_only)
                page.goto(host + "/accounts/login/")
                page.locator("[name=username]").fill("tester")
                page.locator("[name=password]").fill(password)
                page.get_by_role("button", name="Login").click()
                page.goto(host + "/")
                if js:
                    page.wait_for_function("window.htmx?.version === '2.0.4'")
                    form = page.locator("form.dashboard-inline-action").first
                    form.locator("[name=value]").evaluate("(el) => {el.value='invalid'}")
                    form.get_by_role("button").click()
                    expect(page.locator("#dashboard-today-habits [role=alert]")).to_contain_text("Enter a whole number")
                    for pct in ("33%", "67%"):
                        page.locator("form.dashboard-inline-action").first.get_by_role("button").click()
                        expect(page.locator("#daily-progress")).to_contain_text(pct)
                    expect(page.locator("#focus-queue")).to_contain_text("1 habit still needs an entry")
                else:
                    page.locator("form.dashboard-inline-action").first.get_by_role("button").click()
                    expect(page.locator("#daily-progress")).to_contain_text("100%")
                    expect(page.locator("#focus-queue")).not_to_contain_text("Log today's habits")
                page.goto(host + "/habits/one/")
                for n in (3, 5):
                    block = page.locator("#habit-log-block")
                    block.locator("[name=value]").fill(str(n))
                    block.get_by_role("button", name="Save entry").click()
                    expect(block).to_contain_text(f"Current value: {n}")

                if js:
                    page.goto(host + "/reviews/")
                    review = page.locator("#today-review-block")
                    review.locator("[name=mood]").select_option("good")
                    for field in ("energy_level", "overall_score"):
                        review.locator(f"[name={field}]").fill("5")
                    for score in (11, 6, 8):
                        review.locator("[name=focus_score]").fill(str(score))
                        review.get_by_role("button", name="Save review").click()
                        detail = "Value must be between 1 and 10." if score == 11 else f"Focus: {score}/10"
                        expect(review).to_contain_text(detail)
                context.close()
            print("Passed: repeat HTMX saves, validation/correction, live progress/queue and plain HTML saves.")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("htmx", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    run(args.htmx.resolve(), args.chromium)
