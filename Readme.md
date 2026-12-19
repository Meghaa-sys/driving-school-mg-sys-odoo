# FirstGear

**Driving school management API**

FirstGear helps driving schools manage enquiries, enrol learners, schedule driving lessons, and track progress through licensing. It also handles the office work behind each lesson, including invoices, instructor payroll, and reporting.

[Features](#features) · [Quick start](#quick-start) · [API](#api) · [Testing](#testing) · [Project structure](#project-structure)

## Features

| Area | What FirstGear supports |
| --- | --- |
| Enquiries and enrolment | Convert enquiries into learner records, enrol learners in courses, and grant parents access to linked learners. |
| Lesson scheduling | Check instructor qualifications, shifts, leave, vehicle availability, and lesson credits. Manage bookings, reschedules, and cancellations. |
| Training and progress | Record QR-based check-ins and lesson assessments, store private learner documents, and grade practice exams. |
| Licensing | Track licence applications and issuance, manage Regional Transport Office (RTO) test slots, and record appointments. |
| Finance and reporting | Record invoices and payments, calculate instructor payroll from attended lessons, and view dashboards, booking exports, and audit history. |
| Accounts and notifications | Manage access for administrators, office staff, instructors, learners, and parents. Deliver in-app booking updates and lesson reminders. |

```mermaid
flowchart LR
    Enquiry["Enquiry"] --> Enrolment["Course enrolment"]
    Enrolment --> Booking["Lesson booking"]
    Booking --> Attendance["Check-in and assessment"]
    Attendance --> Licensing["Licence tracking"]
```

The API uses **Python, Django, Django REST Framework, and PostgreSQL**. Celery and Redis support scheduled jobs, and the OpenAPI schema documents the API.

## Quick start

You'll need **Python 3.12 or later** and a local **PostgreSQL** database. Create an empty database and a PostgreSQL user that owns it. Ensure that the server has the `btree_gist` extension available for the booking migrations.

### 1. Install dependencies

From the repository root in PowerShell, create a virtual environment for the backend.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure the backend

Set these variables in the same shell. Update the PostgreSQL values to match your local database. Keep the generated secret in the shell for local development. [Environment reference](backend/.env.example)

```powershell
$env:DJANGO_SECRET_KEY = (.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
$env:DJANGO_DEBUG = "true"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:POSTGRES_DB = "firstgear"
$env:POSTGRES_USER = "firstgear"
$env:POSTGRES_PASSWORD = "replace-with-your-local-password"
$env:POSTGRES_HOST = "localhost"
$env:POSTGRES_PORT = "5432"
```

### 3. Migrate and run

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

<details>
<summary>Quick start on macOS or Linux</summary>

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

export DJANGO_SECRET_KEY="$(.venv/bin/python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
export DJANGO_DEBUG=true
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export POSTGRES_DB=firstgear
export POSTGRES_USER=firstgear
export POSTGRES_PASSWORD='replace-with-your-local-password'
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432

.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

</details>

Enter `admin` when `createsuperuser` prompts for a role. Once the server is running, open the [OpenAPI schema](http://127.0.0.1:8000/api/schema/). For course imports, Redis and Celery setup, and deployment settings, see the [backend guide](backend/README.md).

> Django migrations own the API schema. The SQL migrations under `db/` define a standalone PostgreSQL 16 schema for Neon. Use a separate database for that schema. [Database guide](db/README.md)

## API

Sign in with `POST /api/auth/login/` using your username and password. Use the returned access token in the `Authorization: Bearer <access>` header for authenticated requests. `GET /api/auth/me/` returns the signed-in account.

| Path | Purpose |
| --- | --- |
| `/api/schema/` | OpenAPI schema |
| `/api/enquiries/` · `/api/enrollments/` | Enquiry and enrolment workflows |
| `/api/bookings/availability/` · `/api/bookings/` | Check availability and manage lesson bookings |
| `/api/learner-documents/` · `/api/practice-exams/` | Private documents and practice exams |
| `/api/dashboard/` · `/api/reports/bookings.csv` | Role-scoped dashboard and booking export |

The Swagger UI route at `/api/docs/` requires a Django template backend to render. The current settings omit that configuration.

## Testing

From `backend/`, run the default suite with the virtual environment Python. It uses an in-memory SQLite database. On macOS or Linux, use `.venv/bin/python -m pytest`.

```powershell
.\.venv\Scripts\python.exe -m pytest
```

To include PostgreSQL-specific tests for booking overlaps, concurrent reservations, and audit triggers, set `FIRSTGEAR_TEST_POSTGRES=1` and point the `POSTGRES_*` variables at a disposable PostgreSQL instance. The test user needs permission to create a test database. [Backend testing details](backend/README.md)

## Project structure

| Path | Contents |
| --- | --- |
| [`backend/apps/`](backend/apps/) | Accounts, enquiries, training, scheduling, and back-office workflows |
| [`backend/config/`](backend/config/) | Django settings, API routes, and Celery configuration |
| [`backend/tests/`](backend/tests/) | Backend tests for workflows, access control, and database rules |
| [`db/`](db/) | Standalone SQL migrations, seeds, views, and database tests |
| [`neon.ts`](neon.ts) | Neon branch configuration |

See the [implementation plan](backend/IMPLEMENTATION_PLAN.md) for integration and release verification.
