# Food Bridge project status

React and Vite provide the browser app. FastAPI applies authorization, listing validation, matching and donation transitions. SQLAlchemy persists records to SQLite by default. Alembic supplies the baseline schema. A built frontend can run on the same origin as the API.

| Phase | Completed work | Main files | Verification |
| --- | --- | --- | --- |
| 1. Foundation | Persistent accounts, JWT and scrypt authentication, protected routing, profiles, three role-specific layouts and demo seed | `backend/db.py`, `backend/auth.py`, `backend/accounts.py`, `backend/seed.py`, `frontend/src/main.jsx`, `frontend/src/public.jsx` | Three demo sign-ins, protected routes and persistent account lookups |
| 2. Core platform | Listings, food images, admin verification, complaint resolution, account suspension, private pickup details and controlled donation lifecycle | `backend/donations.py`, `backend/insights.py`, `frontend/src/forms.jsx`, `frontend/src/pages.jsx` | Registration, permissions, validation, concurrent claims, expired listings, pickup and distribution |
| 3. Intelligence and interface | Ranked NGO recommendations, urgency and countdowns, map and list discovery, donor declarations, notifications and impact chart | `backend/donations.py`, `backend/insights.py`, `frontend/src/map.jsx`, `frontend/src/chart.jsx`, `frontend/src/style.css` | Score and eligibility checks, map markers, notifications, analytics and mobile workflow |
| 4. Testing and delivery | Automated API and browser checks, initial database migration, runtime configuration, documentation, demo script and built frontend | `tests/`, `migrations/`, `Procfile`, `.env.example`, `README.md`, `TESTING.md`, `DEMO.md` | Eight tests passed, build succeeded and database migration checks passed |

## Remaining beyond the demo

- Optional Gemini assistant deferred.
- Live PostgreSQL integration and production hosting were outside the verified demo. The deployment guide lists the environment settings and production admin setup.
- To use the included build locally, install Python dependencies, apply the migration, seed demo accounts and start the API.
