# Food Bridge

**Rescue Food. Reduce Waste. Restore Hope.**

Food Bridge connects surplus food donors with approved NGOs. Donors publish listings with food handling and pickup information. NGOs discover suitable listings, collect food and record distribution. The administrator verifies NGOs, monitors donations, manages accounts and resolves reports.

## Run locally

Install Python 3.11+. The ZIP includes a built frontend, so you can run it without Node.js. From the folder containing this README, run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.seed
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

On macOS or Linux, substitute `.venv/bin/python` for `.\.venv\Scripts\python.exe`. Open [Food Bridge](http://127.0.0.1:8000/) and select **Sign in**, followed by **Donor demo**, **NGO demo** or **Admin demo**. If a demo button is missing, run the seed command. Demo accounts use a separate set of listings, notifications and impact figures. Use a fresh data directory for a repeatable exhibition run if earlier samples have expired.

To edit or rebuild the frontend, install Node.js 20.19+ or 22.12+, then run `npm --prefix frontend ci` and `npm --prefix frontend run build`. For frontend development, run Uvicorn with `--reload` and run `npm --prefix frontend run dev` in a second terminal. Use [Vite](http://localhost:5173/) for hot reload. Browser geolocation requires permission and a secure origin, with localhost supported for development. You can always enter coordinates manually.

## Architecture

| Layer | Responsibility |
| --- | --- |
| React, Vite, Tailwind CSS and Lucide | Public pages, account flows, role-based workspaces and donation forms |
| Leaflet and OpenStreetMap | Interactive discovery map with coarse donation coordinates and verified NGO markers |
| Recharts | Seven-day trend of recorded redistributed servings |
| FastAPI, Pydantic and SQLAlchemy | Input validation, authorization, matching, image processing and atomic transitions |
| SQLite and Alembic | Local persistence and database revisions |
| JWT and scrypt | Expiring bearer sessions and salted password hashing |

FastAPI serves the built app and JSON API on the same origin. Application time is represented as UTC epoch seconds. The frontend displays deadlines in the browser’s local timezone and the impact chart groups completion by UTC date. FastAPI runs a periodic expiration sweep. Discovery and acceptance evaluate the deadline directly, so a listing cannot be accepted while waiting for the next sweep.

### Database schema

| Table | Keys and purpose |
| --- | --- |
| `users` | Unique email, password hash, role, active/demo flags and timestamps |
| `donor_profiles` | User primary/foreign key, donor type and locality |
| `ngo_profiles` | User primary/foreign key, review status, coordinate, radius, capacity and accepted categories |
| `donations` | Donor and assigned NGO foreign keys, status/deadline index, food, location, photo and lifecycle metadata |
| `food_safety_declarations` | One-to-one donation key, preparation, storage, allergens, packaging and declaration |
| `activity_logs` | Optional donation and actor foreign keys, action and date |
| `notifications` | User and donation foreign keys, unique recipient/donation/event tuple |
| `reports` | Donation and reporter foreign keys, concern, resolution and timestamps |

SQLite foreign keys are enabled. Photos are resized and re-encoded before storage. Exact pickup data is available to the donor and the assigned NGO during collection and after completion. Quoted distances are approximate straight-line distances. The map rounds coordinates to two decimal places, and coordinates may overlap.

### Matching and impact

A candidate NGO must be approved, active, available, within its own radius, accept the food category and have room for the listed servings. Only available, unexpired donations qualify. The score combines distance relative to service radius (35%), remaining pickup time relative to distance (25%), servings relative to capacity (20%), category compatibility (10%) and availability (10%). The urgency score uses 20 km/h as an illustrative planning reference. Critical is up to 60 minutes, high priority is up to 180 minutes, and normal is beyond 180 minutes. The countdown follows the donor’s collection deadline. Donor handling declarations do not determine food safety.

Only completed donations contribute servings and weight. Completion rate divides completions by all listings visible in the current role’s scope. The illustrative CO₂e calculation uses 1 kg CO₂e per kg of food to show the calculation. A real environmental estimate would require a validated factor. Demo statistics are explicitly marked.

## API

Open [Swagger UI](http://127.0.0.1:8000/docs) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). Use `Authorization: Bearer <access_token>` for protected routes.

| Area | Endpoints under `/api` |
| --- | --- |
| Auth | `POST /register`, `POST /login` (form username and password), `GET /me` |
| Profiles | `PUT /me/donor`, `PUT /me/ngo` |
| Listings | `POST /donations` (multipart JSON listing plus optional photo), `GET /donations`, `GET /donations/{id}` |
| Collection | `POST /donations/{id}/transition`, `GET /donations/{id}/matches`, `GET /donations/{id}/photo`, `POST /donations/{id}/reports` |
| Map and dashboard | `GET /organizations`, `GET /impact`, `GET /notifications`, `POST /notifications/read` |
| Administration | `GET /admin/users`, `PATCH /admin/users/{id}`, `PATCH /admin/ngos/{id}`, `GET /admin/reports`, `PATCH /admin/reports/{id}`, `GET /admin/activity` |

The standard lifecycle is `AVAILABLE → ACCEPTED → PICKED_UP → COMPLETED`. Cancellation is allowed before pickup and before the deadline. An assigned NGO can reject unsuitable food before distribution. Listings that miss the deadline before pickup become `EXPIRED`.

## Deployment

The `Procfile` contains release and web commands for platforms that support it. For other hosts, configure these same steps.

1. Install dependencies with `python -m pip install -r requirements.txt`. For PostgreSQL, also install `psycopg[binary]` and set `DATABASE_URL=postgresql+psycopg://…`.
2. Build using `npm --prefix frontend ci` and `npm --prefix frontend run build`. Deploy the built `frontend/dist` directory along with the Python application.
3. Set `FOODBRIDGE_PRODUCTION=1` and generate a unique `FOODBRIDGE_SECRET` of at least 32 characters. Configure HTTPS at the host or reverse proxy. Set `CORS_ORIGINS` only when using a separate frontend origin.
4. Run `python -m alembic upgrade head` once before starting the web process. Create a real admin with `python -m backend.seed --admin-email you@example.com`. The script prompts for a password. Use persistent storage and backups for the database.
5. Start `python -m uvicorn backend.main:app --host 0.0.0.0 --port <port>`. Point health checks at `/api/health`.

Use environment variables or a local copy of `.env.example`. `FOODBRIDGE_DATA` overrides the default data directory for isolated local demos and tests. Production disables demo access. Keep the locally seeded demo instance on loopback or behind access controls.

## Known limitations

- NGO verification uses administrative review. Organization identities and food handling need real operating procedures before a public rollout.
- Reminders are in-app and reflect the current deadline window. A verified NGO’s capacity is a per-listing setting. The application does not reserve capacity across simultaneous collections.
- Public basemap tiles require internet access. The map uses approximate coordinates and the list remains usable without map tiles.
- Login rate limiting, recovery workflows, formal production security review and hosting are outside the verified local demo. Add deployment-level rate limits before exposing sign-in publicly.
- The optional Gemini assistant was deferred. Matching, urgency and impact calculations run locally.

See [DEMO.md](DEMO.md), [TESTING.md](TESTING.md) and [PROJECT_STATUS.md](PROJECT_STATUS.md).
