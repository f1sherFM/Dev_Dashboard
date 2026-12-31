# Dev Dashboard: English and Russian UI

NANDE Workbench now uses one set of Django routes, templates and models for both
languages. The shared, server-rendered RU/EN switcher is available to guests
and owners and requires no JavaScript. Explicit selection persists in the
Django language cookie; browser language is respected before a choice, and
existing English defaults remain. Links to the other configured NANDE apps
and validated summary shortcuts carry only the selected language. Local
filters, dates, and a safe next URL survive a switch; arbitrary cross-origin
redirects and invalid languages are rejected.

The interface strings in dashboard, weekly review, goals, habits, daily and
weekly reflections, projects, account pages, form labels/validation and
localized error pages use gettext. Russian has three plural forms and
context-aware translations; native date inputs retain ISO wire values even
when dates are displayed in Russian. The shared UI uses localized app names
in place of the earlier English-only navigation labels.

Integration payloads are **not translated**: service identifiers, API
responses, persisted enum values, routes, user-authored names, descriptions
and notes remain intact. The receiving Dashboard localizes documented
summary labels and statuses only for HTML rendering and never interprets
arbitrary upstream labels as gettext keys. The built-in habit unit `times`
is localized for display; arbitrary custom units remain user content.
Django's built-in auth/validation/admin framework messages use its own locale
catalogs. Developer-facing identifiers and repository/API docs are unchanged.

## Updating translations

Edit `locale/ru/LC_MESSAGES/django.po` when adding or changing marked UI text.
English is the source language; there are no separate code versions. Run:

```sh
python scripts/check_locales.py --compile --audit-marked
python scripts/check_locales.py --audit-marked
python scripts/check_dashboard_templates.py
python manage.py test dashboard.test_i18n
```

The check compares .po and tracked .mo semantics, rejects missing/fuzzy
translations, verifies named placeholders and plural forms and checks every
marked source string. The template literal audit also rejects new hardcoded visible text or accessibility labels outside gettext markup. The deterministic compiler needs no system gettext
binary. Commit both catalog files, so the existing Docker image can run
without any new runtime dependency or tool installation.

The browser suite `scripts/i18n_smoke.py` accepts a local
HTMX 2.0.4 file and checks the bilingual shell, login, owner page families,
language persistence with a stale query, filtering and real HTMX/no-JS
habit writes at 320px and 1440px. CI checks the catalog and both existing
and bilingual browser flows. No database schema change or deployment needed.
