# First Gear | Driving School Management System

**Project status as of 20 December 2026**  
Includes local changes since `88426c5` on `main`.

First Gear is a web application for managing enrolment, lesson scheduling, instructor feedback and course fees at a driving school. Administrators maintain school records and publish lesson times. Learners book slots and follow their progress. Instructors manage their own lesson lists and record what each learner should practise.

## How a learner moves through the system

1. An administrator creates a course with a fee, lesson duration and lesson count. The administrator adds the learner's contact details, joining date and course, and can assign an instructor.
2. Learners and instructors can register independently with their name, email and chosen password. They sign in immediately. An administrator verifies the person and uses their account code to connect existing school data. A new learner can also create an enrolment by booking their first lesson.
3. An administrator creates a lesson slot for an instructor. The learner books it or an administrator assigns it to them. Both routes check for scheduling conflicts.
4. The instructor marks the booked lesson complete and can add feedback. The learner sees the updated lesson count and any shared notes. The instructor can also keep a private reminder for subsequent lessons.
5. The administrator records payments as they come in. The learner sees the course fee, payments and remaining balance. The school dashboard shows total collections and outstanding fees.

## Implemented workspaces

### Administrator

| Area | Available functions |
| --- | --- |
| Overview | Review learner counts, active instructors, courses, today's schedule, completed lessons, revenue and outstanding fees. |
| Learners | Create and edit enrolments, search by name or phone, assign a course and optional instructor, review balances and payment history, deactivate and reactivate records. |
| Instructors | Maintain names and contact details, manage account access, deactivate and reactivate records. |
| Courses | Create and edit names, descriptions, fees, minutes per lesson and total lessons. Retire and reactivate courses while preserving existing records. |
| Lesson schedule | Create time slots, edit available slots, filter by status, assign learners, mark ended bookings complete, cancel lessons before completion and delete eligible unassigned slots. |
| Payments | Record cash, UPI and card payments with a date, amount and optional notes. Review recorded payments and balances. |
| Account access | Link a registration using its account code, reset a password or link an existing verified Supabase account. Unlinking preserves the registration and school record. |

The admin API also provides lesson histories by learner and instructor, learner filters by course and active status, schedule filters by date and instructor, and payment filters by learner and method. Some of these options are available only through the API.

### Instructor

- See today's bookings, upcoming and completed lesson counts, and the number of assigned learners.
- Browse personal lesson history, filter by status and open lesson details including learner name, phone, course, date and time.
- Mark a booked lesson as completed and write learner-visible progress notes for individual lessons.
- Add, update or clear a private insight for a learner. One insight follows that instructor's lessons with the same learner. Other instructors and the learner do not see it.

### Learner

- Review the enrolled course, upcoming bookings, completed and remaining lessons, fees and outstanding balance.
- Browse all active courses and filter upcoming slots by date directly on the dashboard. Confirm a first booking to enrol in the selected course at the displayed fee. Further bookings use the current course. Cancel future bookings in My lessons.
- Filter personal lessons by status and read instructor feedback by date.
- Review payment amounts, dates, methods, notes and totals.

## Rules and calculations

| Topic | Current behaviour |
| --- | --- |
| Scheduling | New and edited slots must start in the future and last at least one minute. The API checks for overlapping instructor slots and overlapping learner bookings. Cancelled slots are excluded from conflict checks. |
| Booking | A future available slot becomes booked when an active learner is assigned to an active instructor's slot. A learner can choose from available instructors even when their enrolment has a different assigned instructor. |
| Cancellation | A learner can cancel only their own future booked lesson. Cancellation leaves the slot marked cancelled. It does not automatically reopen for another booking. Completed lessons cannot be cancelled. |
| Progress | Remaining lessons equal the current course's lesson count minus completed lessons, with a minimum of zero. The count is informational and does not stop additional bookings. |
| Fees | Balance equals the current course fee minus recorded payments. Multiple instalments are supported. Payments must be positive and cannot exceed the balance. Fee reductions and course transfers cannot put the fee below what the learner has already paid. |
| School totals | Revenue is the sum of recorded payments. Outstanding fees equal all enrolled course fees minus revenue. These totals include inactive learner records. |

For example, a learner on a ₹7,500 course with 20 lessons who has paid ₹3,000 and completed 6 lessons will see **₹4,500 outstanding** and **14 lessons remaining**.

## Account access and data protection

- Administrators sign in at `/admin`. Instructors and learners use `/` and select their role. A management command creates the first administrator profile.
- School logins use Django password hashing and one active session per person lasting up to eight hours. Sign-out, a new sign-in or password reset ends the previous session. School passwords require at least 12 characters. Administrators and existing Supabase accounts use Supabase Auth.
- Previously registered Supabase users can still sign in at `/existing`. Automatic linking requires a unique, active, unclaimed record with a matching confirmed email and role. An administrator can link accounts manually. Unlinking blocks automatic relinking.
- Django validates the access token and checks the current session against Supabase when using PostgreSQL. Permissions restrict access by role and school record.
- PostgreSQL migrations enable row-level security and revoke direct browser access to application tables. School data passes through the Django API.

## Technical structure

| Component | Implementation |
| --- | --- |
| [Frontend](frontend/src/main.jsx) | React 19, Vite, Lucide icons and CSS. Responsive navigation, dashboards, paginated tables, forms, confirmation dialogs, loading states, error messages and an animated driving scene. |
| [Authentication](frontend/src/Auth.jsx) | Supabase JavaScript client, [Django token validation](school/authentication.py) and [account linking](school/accounts.py). |
| [REST API](config/urls.py) | Django and Django REST Framework. The main routes are `/api/me/`, `/api/admin/`, `/api/instructor/` and `/api/learner/`. |
| [Data model](school/models.py) | Eight application tables store school logins, profiles, courses, instructors, learners, lesson slots, payments and private learner insights. Progress notes are stored on lesson slots. |
| Database | Supabase PostgreSQL for the connected application, SQLite for isolated backend tests. The repository includes Django migrations and a [SQL schema snapshot](supabase_schema.sql). |
| [Setup utilities](school/management/commands/) | Create an administrator profile, seed example courses and add or remove unchanged demo records. |

The sample course command provides Two-Wheeler, Car Learner, Car + Licence and Refresher examples. The separate demo dataset contains two courses, two instructors, three learners, five lesson slots and two payments. These are optional examples and do not indicate live enrolment or revenue.

## Verification and remaining work

| Check | Result on 20 December 2026 |
| --- | --- |
| Django test suite | All 33 tests passed with an isolated SQLite test database. Tests cover role access, account linking, school records, booking conflicts, cancellations, progress, private insights and payments. |
| Django model and migration check | No system check issues or ungenerated model changes detected. |
| Frontend production build | Passed without a bundle warning. The largest minified JavaScript file was approximately 233 kB. |
| Live integration | Local PostgreSQL checks passed for concurrent booking, payment retries, migrations, schema snapshot and runtime access using simulated Auth records. Live Supabase email, real sessions and browser workflows remain unverified. |
| Deployment | The [deployment guide](DEPLOYMENT.md) covers the runtime role, migrations, frontend build and Gunicorn setup. Deployment checks flag optional HSTS subdomain coverage and preload. |

### Current limits

- Payments are entered by an administrator. The application does not process online transactions, issue refunds or provide payment editing or deletion through the API.
- Course transfers are blocked for learners with booked or completed lessons. Fee changes also affect balances for existing learners on that course.
- The project has a course example called Car + Licence. There is no separate licence application or driving-test management workflow.
