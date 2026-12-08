# Food Bridge verification

## Results

| Check | Result |
| --- | --- |
| Seven FastAPI and SQLite tests | Passed |
| Chromium desktop and mobile workflow | Passed |
| Vite production build | Passed |
| Fresh SQLite migration, schema comparison, downgrade and re-upgrade | Passed |
| PostgreSQL migration SQL generation | Passed as an offline check |

The API suite covers registration, valid and invalid login, admin-role protection, input and photo validation, NGO verification, discovery filters, matching, address privacy, notifications, cancellation, rejection and reports, suspension, expiry, concurrent acceptance, pickup, distribution and completion-based impact.

The Chromium suite creates a donation as a desktop donor, accepts it as a mobile NGO, checks address privacy and map markers, confirms pickup and distribution, loads impact analytics, and approves an NGO in the admin workspace. It checks for JavaScript errors and horizontal overflow in the mobile collection view. Third-party basemap tile availability is outside this test.

PostgreSQL SQL generation verifies the migration dialect. A running PostgreSQL instance was not used to execute the application paths. No public deployment or independent security audit was performed.

## Re-run

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_api.py
npm --prefix frontend ci
npm --prefix frontend run build
python -m playwright install chromium
```

To run the browser test, start a fresh local instance using the migration and demo seed steps in README.md. In a second shell, set `FOODBRIDGE_TEST_URL` to the running server URL, then run `python -m pytest -q tests/test_browser.py`. Set `FOODBRIDGE_CHROMIUM` only to override the browser executable. The test mutates the demo records and expects the pending sample NGO to be unapproved at the start. Use a fresh `FOODBRIDGE_DATA` directory between runs.

The environment emitted dependency deprecation warnings from pytest/AnyIO and FastAPI’s TestClient. These warnings did not cause test failures.
