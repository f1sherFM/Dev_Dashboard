# Dev Dashboard

Dev Dashboard is a personal operating system for a developer.

It is designed to answer a small set of practical daily questions:

- What are my current important goals?
- What habits did I complete today?
- Did I review my day?
- Which personal projects are active right now?

The project is intentionally built as a serious personal tool and as a backend-focused portfolio project. The goal is not to build an all-in-one life platform on day one. The goal is to build a stable, useful core that is easy to extend later.

## Product Vision

Dev Dashboard combines a few essential workflows into one calm daily workspace:

- goals for medium- and long-term direction
- habits for daily discipline
- reviews for reflection and course correction
- project snapshots for lightweight project monitoring
- a homepage that aggregates the current state of the system

This is still a single-user product line. Multi-user support remains intentionally out of scope for the current version.

## Current Features

The current release includes:

- owner-only authentication with login, logout, and profile page
- goal management
- habit management and daily habit entry logging
- lightweight habit progress layer:
  - current streak
  - last completed date
  - weekly completion count
- daily review creation and history
- project snapshot tracking
- dashboard homepage aggregation
- weekly summary page as a cross-domain read layer
- NANDE health/readiness and authenticated service summaries on the homepage
- selective HTMX enhancements for high-frequency daily actions

Still out of scope:

- charts and analytics
- advanced streak analytics
- AI summaries
- reminders and notifications
- third-party integrations
- calendar sync
- writing data back to other ecosystem services

## Tech Stack

- Python 3.12 (Docker) and 3.14 (both covered by CI)
- Django 5.2
- Django Templates
- HTMX
- SQLite for local development
- PostgreSQL in production via `DATABASE_URL`

The frontend stays server-rendered. HTMX is used only where it reduces friction for repeated daily actions.

## Why This Architecture

The architecture is intentionally conservative.

The project favors explicit Django app boundaries, simple models, and thin HTTP layers. That keeps domain behavior testable, prevents business logic from leaking into templates, and makes later expansion safer.

Core architectural choices:

- writes go through `services.py`
- read-heavy queries and aggregations go through `selectors.py`
- views stay thin
- forms stay thin
- templates do not contain business logic
- dashboard acts as a read layer, not as a separate domain

This structure was chosen because it scales better than putting everything into models or views, but it is still lightweight enough for an MVP.

## Services / Selectors Pattern

The project uses a simple service-selector split.

### Services

Services handle state changes and business workflows.

Examples:

- `goals/services.py`
- `habits/services.py`
- `reviews/services.py`
- `projects_overview/services.py`

Typical responsibilities:

- create and update domain objects
- generate immutable slugs
- enforce workflow rules such as `completed_at` behavior
- wrap multi-step writes in `transaction.atomic()` where appropriate

### Selectors

Selectors handle query logic and aggregation.

Examples:

- `goals/selectors.py`
- `habits/selectors.py`
- `reviews/selectors.py`
- `projects_overview/selectors.py`
- `dashboard/selectors.py`

Typical responsibilities:

- list filtering
- lookup helpers
- recent-entry retrieval
- homepage aggregation across apps

This split keeps the read model and write model clear, which improves testing and reduces duplication across views.

## HTMX Strategy

HTMX is used selectively, not as the primary architecture.

Current HTMX use cases:

- habit logging without a full page reload
- today review save-and-refresh flow
- small block refreshes that improve daily mobile usage

Why this approach:

- it reduces friction for repeated daily actions
- it preserves a simple server-rendered architecture
- it avoids adding a frontend framework for a problem Django already solves well

## Database Strategy

The project uses a pragmatic database strategy:

- local development defaults to SQLite
- production uses PostgreSQL when `DATABASE_URL` is provided

This is configured in Django settings as:

- `DATABASE_URL` present -> parse and use PostgreSQL
- otherwise -> use local `db.sqlite3`

Why this approach:

- SQLite keeps local setup fast and simple
- PostgreSQL remains available for deployment realism
- the MVP avoids PostgreSQL-only model features, which keeps the application portable

## Project Structure

```text
Dev Dashboard/
|-- accounts/
|-- api/
|-- config/
|-- core/
|-- dashboard/
|-- goals/
|-- habits/
|-- projects_overview/
|-- reviews/
|-- static/
|-- templates/
|-- .env.example
|-- manage.py
|-- README.md
`-- requirements.txt
```

App responsibilities:

- `accounts`: auth and profile
- `goals`: meaningful objectives and lifecycle management
- `habits`: habits and daily entry logging
- `reviews`: daily reflections
- `projects_overview`: high-level project monitoring
- `dashboard`: aggregated homepage read layer
- `api`: reserved for future integrations
- `core`: shared utilities only

## Domain Overview

### Profile

Uses Django `User` plus a minimal `Profile`.

### Goal

Represents meaningful objectives with:

- immutable auto-generated slug
- type, status, and priority choices
- deadline support
- completion tracking through `completed_at`
- archive flag for lifecycle management

### Habit

Represents repeatable behavior with:

- immutable auto-generated slug
- frequency, target count, and unit
- active/inactive state

### HabitEntry

Tracks habit completion by day using a simple integer `value`.

Examples:

- `1` for done
- `0` for not done
- higher values for count-based habits

Database rule:

- one `HabitEntry` per habit per date

### DailyReview

Represents a daily reflection with:

- one review per date
- mood, energy, focus, overall score
- wins, problems, lessons, tomorrow plan

### ProjectSnapshot

Represents a high-level project monitor with:

- immutable auto-generated slug
- practical status choices
- `current_focus`
- `next_step`
- optional repo/demo URLs

This is intentionally not a task manager.

## Dashboard Homepage

The homepage aggregates the information needed most often during the day:

- today's habits
- today's review state
- top active goals
- active project snapshots

The dashboard is designed to stay useful and uncluttered. It should be readable on desktop and comfortable on mobile.

## Weekly Summary

The weekly summary is a read-only reflection layer built on top of the existing core data.

It aggregates:

- weekly habit completion counts
- habits with no completions during the week
- review coverage and average scores
- active goals, completed goals, and near-deadline goals
- active project focus and next-step visibility

It is intentionally not a reporting engine. The goal is to support weekly reflection, not build analytics for analytics' sake.

## Setup

### 1. Create a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Create local environment variables

```powershell
Copy-Item .env.example .env
```

Update `.env` if needed:

```env
DJANGO_ENV=development
DEBUG=True
SECRET_KEY=
ALLOWED_HOSTS=127.0.0.1,localhost,testserver
TIME_ZONE=Asia/Yekaterinburg
DATABASE_URL=
```

### 4. Run migrations

```powershell
python manage.py migrate
```

### 5. Provision the single workspace owner

```powershell
python manage.py createsuperuser
```

Set `NANDE_OWNER_USERNAME` to that account's exact username in the local
environment. The application allows only this active account to sign in,
including to Django admin. Existing installations with exactly one active
account may omit this setting. If more than one active account exists and no
owner is selected, authentication fails closed until an operator explicitly
selects the intended owner. Existing accounts/data are not removed. Public
registration is disabled even for a fresh database. Use the local management
command for owner provisioning and sign in again after upgrading.

### NANDE service integration

Health checks expose only status. The private ecosystem summary requires a
service-specific `NANDE_SUMMARY_TOKEN`. Generate and distribute this secret
outside Git. A missing configured token disables the summary (403); missing or
incorrect bearer credentials receive 401. The endpoint sends no-store responses
and browser login is not an alternative to its bearer credentials.

For an authenticated dashboard to fetch a remote Dev Dashboard or Knowledge
System summary, explicitly configure the corresponding
`DEV_DASHBOARD_SUMMARY_URL` / `KNOWLEDGE_SYSTEM_SUMMARY_URL` and
`DEV_DASHBOARD_SUMMARY_TOKEN` / `KNOWLEDGE_SYSTEM_SUMMARY_TOKEN`. Each
consumer token must match the respective producer's token; do not share
producer secrets between services. Use trusted internal endpoints or HTTPS;
never put a token in a URL. No credentials are sent to health endpoints,
Knowledge Base or Team Task Manager; redirects are not followed. Unconfigured
local Dev Dashboard summaries use the local owner-only read layer. Signed-out
visitors only see health status. A failed provider cannot prevent the others
from displaying; an incompatible/unauthorized summary remains unavailable.

The admin-record repair migrations preserve existing valid slugs and assign
usable slugs to old blank or invalid ones. A completed legacy goal whose
completion date was never recorded remains unknown, rather than receiving an
invented historical timestamp. Review such records manually; new status
transitions through admin track their completion date. Legacy records whose slug is
literally `create` retain their IDs and edit/log URLs; their detail links use
`detail/create/` within the corresponding module instead of shadowing its
create form. Newly allocated slugs avoid the reserved segment.

### 6. Start the development server

```powershell
python manage.py runserver
```

Open:

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/admin/`

## Container / production

The default mode is `DJANGO_ENV=production`: set a generated unique
`SECRET_KEY` (50+ characters), explicit `ALLOWED_HOSTS` and `DEBUG=False`.
For a local checkout use the example development env; for a disposable test
process use `DJANGO_ENV=test`. Never deploy a development .env. With multiple
active accounts set the owner explicitly as described above. Configure the
database before rollout and back it up before migrations; entrypoint migrates
and collects static files. Gunicorn and the loopback liveness probe share
`PORT` (1–65535; default 8000). Publish the same container port, e.g.
`docker run --env-file <production-env> -e PORT=8765 -p 8765:8765 <image>`.
Set TLS/proxy and secure cookie settings for your trusted reverse proxy;
only the non-sensitive /healthz/ endpoint is exempt from SSL redirect for
the internal health check.

## Running Tests

Run the workflow-oriented test suite:

```powershell
$env:DJANGO_ENV = "test"
python manage.py test --noinput
```

Run Django system checks:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
```

CI runs full discovery on SQLite and PostgreSQL 16, including core health and
summary tests. External integrations are tested with stubbed responses, not
deployed NANDE services. The container job checks actual HTTP readiness on
both the default and an assigned port. The Chromium job uses the same pinned
HTMX as the app and a disposable SQLite server; it submits forms twice,
corrects validation errors, checks the focus queue and progress updates, and
repeats habit logging with JavaScript disabled. Run `scripts/browser_smoke.py
--help` for the local entry point (install the browser extras used in CI first).

## Screenshots

### Dashboard Home

![Dashboard home](docs/screenshots/dashboard-home.png)

### Goals

![Goals](docs/screenshots/goals.png)

### Habits

![Habits](docs/screenshots/habits.png)

### Today Review

![Today review](docs/screenshots/today-review.png)

### Project Overview

![Project overview](docs/screenshots/projects-overview.png)

### Weekly Summary

![Weekly summary](docs/screenshots/weekly-summary.png)

## Current Quality Focus

This project prioritizes:

- explicit architecture
- clean domain boundaries
- useful MVP behavior
- low-friction daily interactions
- test coverage around workflows and invariants

It intentionally does not prioritize visual complexity or speculative features over maintainability.

## Future Extensions

Possible future work after the MVP:

- streak analytics
- deeper dashboards
- third-party integrations
- new ecosystem workflows

Those are postponed intentionally until the current core proves itself in real use.
