# FirstGear implementation plan

The workspace was empty when development started. Django migrations are the sole schema authority; review migrations and PostgreSQL exclusion constraints with Layana before applying them to a shared database. API contracts and examples should be reviewed with Megha as endpoints are implemented.

1. Foundation: environment-backed PostgreSQL settings, UUID user, authentication, revocation, account lifecycle, authorization, throttling and OpenAPI. Verify security and authentication tests before enabling endpoints.
2. Core: enquiries and conversion history, learner and guardian permissions, private documents, course and enrollment snapshots, instructor qualifications/shifts/leave, vehicle resources and configurable seed data.
3. Scheduling: atomic entitlement ledger, PostgreSQL range exclusion constraints for active instructor and vehicle allocations, availability and concurrency tests; cancellation and rescheduling as atomic transitions.
4. Attendance and progress: expiring signed QR, transactional attendance, immutable assessments, scoped history.
5. Learning, licensing and finance: secret examination answers, calendar-based licence dates, RTO resource allocation, decimal invoices/payments and attendance-based payroll.
6. Automation and reporting: transactional notification dispatch, Celery schedules, role-scoped dashboards and CSV exports, immutable audit events.
7. Security and quality: end-to-end PostgreSQL integration, concurrent booking tests, permission and IDOR review, performance and deployment checks.

Dependencies: User precedes profiles and role assignments; learner, course and instructor precede enrollment and scheduling; enrollment, vehicle and shifts precede bookings; bookings precede attendance, assessments and payroll; learner precedes documents, licensing and finance. Notifications and reporting consume domain events and records. Account and financial changes require audit records. All externally visible endpoints require explicit scoped permissions.

The application now implements the internal workflows in phases 1 through 6. The README describes the operating rules for practice exams, appointments, document access, payments, payroll, and notifications. Payment records, test appointments, and reminders are managed inside FirstGear.

Before release, run the PostgreSQL-only overlap, concurrency, and audit tests against a disposable database. Verify the Celery worker and Beat against Redis, run the deployment check with the intended HTTPS settings, and measure booking and reporting performance against representative data. Coordinate schema review and shared database migration with Layana and API contract review with Megha.
