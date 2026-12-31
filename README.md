# Dev Dashboard · NANDE Workbench 2.0

**Personal command center for a developer.** A calm place to decide what matters today, build daily discipline, reflect on progress, and keep personal projects moving.

**English** · [Русский](README.ru.md) | [Quick start](#quick-start) · [Architecture](#architecture) · [Integration](#nande-ecosystem) · [Testing](#testing)

`Python 3.12 / 3.14` · `Django 5.2.20 LTS` · `HTMX 2.0.4` · `SQLite / PostgreSQL` · `Docker`

![English Today workbench with habit progress, review status and active goals](docs/screenshots/workbench-today-en.webp)

<sub>Workbench 2.0, desktop · English interface · synthetic demonstration data.</sub>

## Why Dev Dashboard?

Dev Dashboard follows a deliberately small, single-owner daily loop: plan, act, record, reflect, repeat. It is the **Home** application in the NANDE ecosystem. It is not a collaborative task manager, a calendar, or a full analytics platform. It keeps goals, habits, daily reviews and personal project snapshots together without turning each of them into another inbox.

## What you can do

| Workflow | Available today |
| --- | --- |
| Today | Dated overview, habit progress and target attainment, review status, active goals, project pulse and an actionable focus queue. |
| Habits | Create habits with targets and units; log one entry per habit/date, distinguish missing/zero/partial/target-reached states, amend the amount and note, see streaks and weekly completion. |
| Daily reflection | Record mood, energy, focus, overall score, wins, problems, lessons and tomorrow's plan; update an existing review or inspect earlier dates. |
| Weekly reflection | Navigate actual calendar weeks; inspect daily habit and review coverage, completion totals, near-deadline goals and current project focus. Missing records are not presented as zero progress. |
| Goals | Track type, priority, deadline and lifecycle; completion dates and archive state; search, filter and browse paginated records. |
| Projects | Lightweight snapshots of current focus, next step, status and optional repository/demo links; search, filter and pagination. Detailed task execution belongs in Team Task Manager. |
| Ecosystem | View independently checked service health/readiness and configured summaries; jump to the other NANDE applications without sharing authentication. |

## Interface

Workbench 2.0 puts the daily work first. On desktop, an action-oriented habit/focus area sits beside reviews, goals and projects; on narrow screens the layout collapses into one accessible column. Frequently used actions update targeted fragments with HTMX, while normal browser forms and links remain available without JavaScript.

![English weekly summary with actual day-by-day habit and review coverage](docs/screenshots/workbench-weekly-en.webp)

<sub>Weekly summary · real seven-day reflection, with current goal and project context.</sub>

| Russian desktop | English mobile |
| --- | --- |
| ![Russian Today page](docs/screenshots/workbench-today-ru.webp) | ![Mobile Today page in English](docs/screenshots/workbench-mobile-en.webp) |

Switch **RU / EN** in the top navigation. One server-rendered application serves both languages, with language preference retained on a revisit and passed via navigation to configured NANDE apps. User-authored titles, descriptions, units and notes remain exactly as entered. Persisted enums and integration payloads are not translated. See the [localization guide](docs/localization.md) and [shared design system](docs/design-system.md).

<sub>All screenshots are real captures from disposable synthetic test data; they are illustrative, not live personal records.</sub>

## Quick start

Use Python 3.12 or 3.14 and Git. The commands below use the released default branch (`main`) and the local development example, not production settings.

### 1. Install

```sh
git clone https://github.com/f1sherFM/Dev_Dashboard.git
cd Dev_Dashboard
python -m venv .venv
```

Activate the virtual environment and copy the example configuration.

<details>
<summary>Linux / macOS</summary>

```sh
source .venv/bin/activate
cp .env.example .env
```
</details>

<details>
<summary>Windows PowerShell</summary>

```powershell
.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```
</details>

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```

### 2. Configure the owner

Edit your local `.env` using [.env.example](.env.example). These are development-only example values:

```dotenv
DJANGO_ENV=development
DEBUG=True
SECRET_KEY=
ALLOWED_HOSTS=127.0.0.1,localhost,testserver
TIME_ZONE=Asia/Yekaterinburg
DATABASE_URL=
NANDE_OWNER_USERNAME=your-owner-username
```

Replace `your-owner-username` with the exact username created above. A single active account can be inferred when no owner is set; with multiple active accounts, sign-in fails closed until an owner is selected. Public registration is disabled. To change the owner, explicitly update the setting; sign in again after upgrading. Existing accounts/data are not automatically deleted.

### 3. Run

```sh
python manage.py runserver 127.0.0.1:8101
```

Open <http://127.0.0.1:8101/> and sign in. Administration is at <http://127.0.0.1:8101/admin/>. Port 8101 matches the example NANDE navigation. If you choose another host or port, update the configured Home and health URLs and any trusted CSRF origins accordingly.

SQLite is the local default. Supply an appropriate `DATABASE_URL` for PostgreSQL, including in production.

## NANDE ecosystem

Each application is independently deployable and has its own authentication boundaries. Dev Dashboard aggregates **read-only** health and summary information and presents validated shortcuts, rather than writing into other services.

| Product | Responsibility | Default development address |
| --- | --- | --- |
| **Dev Dashboard** | Daily direction, discipline and reflection | `127.0.0.1:8101` |
| [Knowledge System](https://github.com/f1sherFM/knowledge_System) | Private structured notebook and working knowledge | `127.0.0.1:8102` |
| [Knowledge Base](https://github.com/f1sherFM/knowledge_base) | Reference library, reading and publishing | `127.0.0.1:8103` |
| [Team Task Manager](https://github.com/f1sherFM/Team_Task_Manager) | Workspaces, projects and concrete task execution | `127.0.0.1:8104` |

See [.env.example](.env.example) for navigation (`*_URL`), availability (`*_HEALTH_URL`), TTM readiness (`TASK_MANAGER_READINESS_URL`) and summary configuration (`*_SUMMARY_URL`). Health and summary are independent: an unconfigured service is not assumed to be online, a failed or incompatible response is not silently treated as a zero, and valid summaries remain available if another provider fails. Signed-out visitors see health status only.

### Preview all four apps locally

Different ports on the same host still share browser cookies. To keep all four independent Django sessions and CSRF cookies separate in one browser, use different loopback hosts for the simultaneous preview. In each app's local `.env`, set the same navigation map:

```dotenv
DEV_DASHBOARD_URL=http://127.0.0.11:8101
KNOWLEDGE_SYSTEM_URL=http://127.0.0.12:8102
KNOWLEDGE_BASE_URL=http://127.0.0.13:8103
TASK_MANAGER_URL=http://127.0.0.14:8104
```

Bind Home with `python manage.py runserver 127.0.0.11:8101`, adding `127.0.0.11` to Home's `ALLOWED_HOSTS`. Bind each other app to its own host and port above, and allow that app's own host. Update the explicitly configured health, readiness, summary and trusted CSRF URLs in each app's local `.env` to the corresponding host and port. Leave optional private summary URLs and tokens unset unless intentionally testing that integration. Sign in separately on each host. If the OS does not support these loopback aliases, use separate hostnames resolving to loopback instead; different ports alone are not sufficient. For a single-app start the original `127.0.0.1:8101` address remains supported.

### Private summary access

- `GET /healthz/` exposes non-sensitive status.
- `GET /ecosystem/summary/` is private and requires `Authorization: Bearer …` matching the producer's `NANDE_SUMMARY_TOKEN`. An unconfigured producer returns 403; missing or incorrect bearer credentials return 401. Summary responses are not cacheable; browser login does not substitute for the token.
- For a remote Home or Knowledge System summary, configure `DEV_DASHBOARD_SUMMARY_URL` / `KNOWLEDGE_SYSTEM_SUMMARY_URL` and matching `DEV_DASHBOARD_SUMMARY_TOKEN` / `KNOWLEDGE_SYSTEM_SUMMARY_TOKEN` on the consumer. Each token matches its corresponding producer, not another application. Without remote Home configuration, the local owner-only read layer is used.
- Send credentials only to trusted internal or HTTPS summary endpoints. Never put tokens in URLs or Git. No credentials are forwarded to health probes, Knowledge Base or TTM; redirects are not followed. Unauthenticated or failed providers can remain unavailable.
- Test fixtures stub external responses. The screenshot data and local test results do not demonstrate production availability or deployment.

## Architecture

```text
HTTP request → view / form → service (write) or selector (read)
                                         ↓
                                    Django ORM
                                         ↓
                                   SQLite or PostgreSQL

Django templates ← rendered data → HTMX fragment or full HTML
```

The conservative service–selector split keeps workflow rules out of templates and aggregation out of write paths. App services handle state changes (including immutable slug and completion rules) and use `transaction.atomic()` for multi-step writes as appropriate. Selectors handle filtering, bounded lookups and cross-domain aggregation. The dashboard is a read layer, not a separate data domain.

| App | Domain responsibility |
| --- | --- |
| `accounts` | Django user, minimal profile, owner-only admission |
| `goals` | Goal lifecycle, priority, deadline and completion |
| `habits` | Habit definitions and daily entries (unique habit/date) |
| `reviews` | Structured daily reflection (unique date) |
| `projects_overview` | High-level project snapshots |
| `dashboard` | Today, weekly aggregation, presentation and integration selectors |
| `core` / `config` | Shared utilities, ecosystem endpoints, settings and deployment |
| `api` | Reserved space for future integrations |

Frontend templates are server-rendered by Django, with HTMX 2.0.4 and minimal JavaScript for focused enhancements. Gunicorn, WhiteNoise and PostgreSQL support container deployment. English is the source language; recorded Russian gettext catalogs are compiled and checked without system gettext tools.

## Deployment and upgrades

The default mode is `DJANGO_ENV=production`, which requires a unique, generated `SECRET_KEY` (50+ characters), explicit `ALLOWED_HOSTS`, and `DEBUG=False`. Never deploy the development `.env`. Configure `DATABASE_URL`, the owner and any summary tokens outside Git. Set `SECURE_PROXY_SSL_HEADER`, trusted origins, secure cookies, SSL redirect and HSTS only as appropriate for your trusted TLS proxy. Language cookies follow the session cookie secure setting. Back up the database before migrations, then verify the deployed services; a successful CI build is not a production deployment.

The entrypoint waits for the database, migrates, collects static files and starts Gunicorn. It uses `PORT` (1–65535; default 8000), also used by the internal liveness probe. With a prepared production-only `production.env` file:

```sh
docker build -t nande-dashboard .
docker run --env-file production.env -e PORT=8765 -p 8765:8765 nande-dashboard
```

Only `/healthz/` is exempt from SSL redirect for internal liveness. Configure a persistent database; do not rely on an ephemeral container filesystem for production records.

Upgrade notes for older data: existing valid slugs are retained. The repair migration assigns usable slugs to invalid/blank legacy rows. Goals with an unknown historical completion date retain that unknown value; review such records manually. New admin status transitions track completion. Legacy `create` slugs preserve old record identity and edit/log URLs; details move to `detail/create/` to avoid shadowing the create form. Newly allocated slugs avoid the reserved segment.

## Testing

With dependencies installed and a disposable test configuration, run these checks (`DJANGO_ENV=test`). Do not use a production database for tests.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
python scripts/check_locales.py --audit-marked
python scripts/check_dashboard_templates.py
```

Set `DJANGO_ENV=test` in the process environment (`export DJANGO_ENV=test` in a POSIX shell; `$env:DJANGO_ENV = "test"` in PowerShell) before running them.

For browser checks, install Playwright and its Chromium browser, and supply a local HTMX 2.0.4 JavaScript file. The scripts use isolated synthetic data, exercise real HTMX and native HTML forms, and do not require a live account.

```sh
python -m pip install playwright==1.66.1
python -m playwright install chromium
npm install --prefix .venv/browser --no-save --ignore-scripts htmx.org@2.0.4
python scripts/browser_smoke.py .venv/browser/node_modules/htmx.org/dist/htmx.min.js
python scripts/workbench_smoke.py .venv/browser/node_modules/htmx.org/dist/htmx.min.js
python scripts/i18n_smoke.py .venv/browser/node_modules/htmx.org/dist/htmx.min.js
```

[GitHub Actions configuration](.github/workflows/checks.yml) checks Python 3.12 / 3.14 with SQLite and PostgreSQL 16, migrations, complete gettext catalogs and template literals, container HTTP liveness at standard and custom ports, and Chromium workflows including RU/EN language persistence, responsiveness, validation and native/HTMX writes.

## Further documentation

- [Workbench 2.0 decisions and verification](docs/workbench-2.0.md)
- [NANDE design system](docs/design-system.md)
- [English / Russian localization and catalog maintenance](docs/localization.md)
- [Implementation plan](IMPLEMENTATION_PLAN.md) and [roadmap](ROADMAP.md) — historical planning context, not a promise of shipped features.

Current scope deliberately excludes advanced charts and analytics, AI summaries, reminders/notifications, external third-party or calendar sync, SSO and cross-product writes. The next improvements should follow real owner feedback.
