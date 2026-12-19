# Driving School Admin API

A small Django REST API. Supabase Auth signs users in; this server verifies their access tokens and checks the local profile role. All application database operations go through Django.

## Setup (PowerShell)

1. Create a Supabase project and an Auth user for the admin. Copy that user's UUID from Authentication > Users.
2. Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

3. Edit `.env`: set a strong `DJANGO_SECRET_KEY`, allowed hosts and frontend CORS origins. Fill `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` using the Supabase database connection details. Use the appropriate direct or session pooler connection for your network. SSL defaults to `require`. Keep this file private.
4. Set `SUPABASE_URL` to the project URL and `SUPABASE_JWT_ALGORITHM` to the algorithm of its active Auth signing key (`ES256`, `RS256`, or legacy `HS256`). ES256 and RS256 use Supabase's published JWKS; HS256 requires the **JWT signing secret** in `SUPABASE_JWT_SECRET`. This is not the service-role key. See [Supabase signing keys](https://supabase.com/docs/guides/auth/signing-keys). When changing signing algorithms, update this configuration; tokens using a different algorithm are rejected.
5. Migrate, create the admin profile, seed courses and run:

```powershell
python manage.py migrate
python manage.py create_admin_profile <supabase-user-uuid> "Admin Name" admin@example.com
python manage.py seed_courses
python manage.py runserver
```

The command checks that the Auth UUID and verified email match before granting admin access. It will not overwrite an existing profile. The seed command adds examples only if a course name is absent. The Refresher example is one ?700 lesson, because a course requires a total lesson count; create another enrollment to track another lesson.

Django creates the six application tables through migrations. Supabase can expose public-schema tables via its Data API: enable RLS and deny direct `anon` and `authenticated` access to these tables, or place them in a schema not exposed by the Data API. Use a backend database role with the necessary permissions. Never put the database password, JWT secret, or service-role key in Next.js. Production deployments must use HTTPS, a strong secret, `DEBUG=False`, restrictive hosts and CORS origins, and a production WSGI/ASGI server.

## Local tests

```powershell
$env:USE_SQLITE="True"
python manage.py migrate
python manage.py test school
```

SQLite is only for local development; PostgreSQL row locks are required for concurrency protection. Unset the variable to return to Supabase: `Remove-Item Env:USE_SQLITE`. The tests use locally signed test JWTs and do not contact Supabase. A PostgreSQL-backed concurrency test and a live Supabase integration test should be run in your deployment environment.

## Relationships and behavior

- Profiles use the Supabase Auth UUID. Each role has its own API. Administrators link verified users from the instructor and learner lists. Deactivation blocks access immediately on the next API request.
- Each learner belongs to a course and can have an assigned instructor. Each slot belongs to an instructor and may reference a learner. Each payment belongs to a learner. Foreign keys protect history; deleting a course, instructor or learner via the API deactivates it.
- `duration` is minutes per lesson. A learner's balance is their current course fee minus their payments. Fee or course changes that would make existing payments exceed the fee are rejected. Revenue and outstanding include inactive learners, preserving historical amounts.
- A slot is created available; only available slots can be edited or assigned. Cancel preserves it, including any learner; only an unbooked available/cancelled slot can be deleted. Completed lessons are included in reports but marking completion is reserved for future functionality. Cancelled slots do not block time.
- PostgreSQL transactions lock instructor rows when creating/editing slots, learner rows when booking, and course and learner rows for payment/fee changes. Adjacent slots are allowed; overlapping slots are rejected. These guarantees assume all writes use this API, not direct SQL or Supabase's Data API.
- Dashboard today's lessons counts booked lessons today; upcoming counts booked lessons after today; completed counts all completed records. Dates use `TIME_ZONE`.

## API

The table below lists admin routes. Every route requires `Authorization: Bearer <supabase_access_token>`. Missing or invalid tokens return 401; authenticated users without an admin profile return 403. Successful JSON is `{ "success": true, "message": "Success", "data": ... }`; validation errors contain `success`, `message`, and field-level `errors`. Lists have `count`, `next`, `previous`, and `results` inside `data`. The slot DELETE returns HTTP 204 without a body.

| Route | Methods | Purpose |
| --- | --- | --- |
| `/api/me/` | GET | Current active role and name for any linked account |
| `/api/admin/{instructors or learners}/{id}/account/` | POST, DELETE | Link using the record email or unlink with `?user=<current-user-uuid>` |
| `/api/admin/dashboard/` | GET | Counts and financial totals |
| `/api/admin/courses/` | GET, POST | List/create courses |
| `/api/admin/courses/{id}/` | GET, PUT, PATCH, DELETE | Detail/update/deactivate |
| `/api/admin/instructors/` | GET, POST | List/create instructors |
| `/api/admin/instructors/{id}/` | GET, PUT, PATCH, DELETE | Detail/update/deactivate |
| `/api/admin/instructors/{id}/lessons/` | GET | Schedule |
| `/api/admin/learners/` | GET, POST | List/create; filters `search`, `course`, `is_active` |
| `/api/admin/learners/{id}/` | GET, PUT, PATCH, DELETE | Detail/update/deactivate |
| `/api/admin/learners/{id}/lessons/` | GET | Lesson history |
| `/api/admin/learners/{id}/payments/` | GET | Paginated payments and balance |
| `/api/admin/slots/` | GET, POST | List/create; filters `date`, `instructor`, `status` |
| `/api/admin/slots/{id}/` | GET, PUT, PATCH, DELETE | Detail/edit/delete unbooked |
| `/api/admin/slots/{id}/assign-learner/` | POST | Assign `{ "learner": "uuid" }` |
| `/api/admin/slots/{id}/cancel/` | POST | Preserve and cancel |
| `/api/admin/payments/` | GET, POST | List/create; filters `learner`, `payment_method` |
| `/api/admin/payments/{id}/` | GET | Detail |
| `/api/admin/payments/summary/` | GET | Revenue and outstanding |

## Examples

After logging in with Supabase Auth, Next.js can obtain its user's access token and send it to Django (the publishable Supabase key used for Auth is separate from server secrets):

```js
const { data: { session } } = await supabase.auth.getSession();
const response = await fetch('http://localhost:8000/api/admin/learners/', {
  headers: { Authorization: `Bearer ${session.access_token}` }
});
const body = await response.json();
```

Example request bodies (supply real UUIDs):

```http
POST /api/admin/learners/
Authorization: Bearer <access_token>
Content-Type: application/json

{"name":"John","phone":"9876543210","address":"Main Street","course":"<course-uuid>","joined_date":"2026-12-19"}
```

```http
POST /api/admin/slots/
Authorization: Bearer <access_token>
Content-Type: application/json

{"instructor":"<instructor-uuid>","lesson_date":"2026-12-20","start_time":"09:00:00","end_time":"09:45:00"}
```

```http
POST /api/admin/payments/
Authorization: Bearer <access_token>
Content-Type: application/json

{"learner":"<learner-uuid>","amount":"500.00","payment_date":"2026-12-19","payment_method":"upi"}
```
