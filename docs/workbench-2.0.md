# Dev Dashboard 2.0 — daily workbench

## UX decisions

The signed-in home should answer **what to do today**, not present the product as a portfolio. Four connected applications share the [NANDE design system](design-system.md), with Home retaining a teal accent and independent owner sign-in.

| Existing friction | Workbench implementation |
|---|---|
| Two sticky headers plus generic Home line | Shared 60px app switcher, compact product navigation, active route and keyboard skip; no redundant topbar. Below 1100px product navigation stays in document flow; mobile app switcher is also non-sticky. |
| Oversized hero and service cards precede the work | Dated daily header, four true metrics, habit workbench and actionable focus queue on the left, review/goals/projects alongside on desktop; single primary column on mobile. Service health and existing links remain below daily work. |
| A zero-valued entry previously looked successful, and later corrections needed extra effort | Distinct not logged, non-positive logged, partial and target-reached states. Unlogged habits first, one-button target logging only when missing, explicit actual amount/editor, and today's value plus note prefilled on correction. |
| The weekly report looked generic and did not visually separate missing days from zero | Seven actual dates with positive/all logged entries and review state, a single previous/current/next navigation, selected-week totals and explicitly current project/goal snapshots. |
| Long daily review form, historical save heading incorrectly says today | Three groups (check-in, reflect, tomorrow), compact score fields, correct saved date and clear validation feedback. |
| Long collections without search and full history fetched for recent habit entry | Native GET query/state filters and result count, 30-item pagination retaining query/state, distinct empty/no-match states; habit previews fetch only the latest entry per displayed habit. |
| Ecosystem integration status lacked a check timestamp and shortcuts | Existing validated summary links shown for the owner, check time displayed, real zero and unavailable are separate. Guest health remains public; no new fetch or auth path. |

## Contracts and semantics

- Django templates/HTMX, no new framework or runtime dependency.
- Preserve owner-only admission, CSRF, bearer summary API and transport/URL validation, all existing endpoints, model schema, migrations, service/selector architecture.
- Positive habit values still count toward existing daily/weekly completion and streak semantics. Target-reached is a separate presentation metric; no redefinition of historical completion, API fields, or data migration. Negative/zero values are recorded but are not positive progress. The weekly strip includes historical retired habits with actual entries.
- Native links and GET/POST forms remain functional without JS. HTMX target IDs, OOB refresh of progress/focus, response status/validation and no-network daily widgets are retained. The app strip uses configured URLs, never implies shared authentication.
- Search terms are bounded and states allowlisted. Default All preserves inactive/archived records. Date navigation preserves existing first/last-week rules.

## Verification

Run the existing Django checks, migration check and test suite on SQLite and PostgreSQL via the existing GitHub Actions matrix:

```sh
DJANGO_ENV=test python manage.py check
DJANGO_ENV=test python manage.py makemigrations --check --dry-run
DJANGO_ENV=test python manage.py test --noinput
```

The existing and new Chromium checks use disposable synthetic data, a local copy of pinned HTMX 2.0.4 and no external network requests:

```sh
python scripts/browser_smoke.py /path/to/htmx.min.js
python scripts/workbench_smoke.py /path/to/htmx.min.js --screenshots /tmp/dd-screenshots
```

The new acceptance test exercises guest and owner navigation, 320/390/768/1440px widths, app links/current app, keyboard focus/skip, target sizes, overflow, real HTMX and native habit correction, filtered search, past-day review, and optional screenshots. `dashboard/test_workbench.py` adds domain/presentation and auth regressions, selected-week boundaries, pagination/query encoding and bounded latest-entry fetching.

## Scope left for a later iteration

No live data, token configuration, deployment or cross-service SSO; no advanced charts, tracking notifications, cross-product writes, or dark theme. The new view focuses on the existing daily loop; feedback from an owner playtest should determine further enhancements. Existing integration requests still happen when the full Home loads, with the established bounds; inline log refreshes remain local.
