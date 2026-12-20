# First Gear frontend

A React frontend for the existing Django API. It includes admin, instructor, and learner workspaces.

## Explore with mock data

Run `npm.cmd install` and `npm.cmd run dev` from `frontend`, then open [the demo](http://127.0.0.1:3000/demo). No backend, credentials or database setup is needed. The development sign-in page also links to the demo.

The demo starts with 10 instructors, 200 learners and 10 courses. The schedule uses your local date. Use the role menu to switch between the administrator, any instructor and learner Asha Nair. Bookings, progress notes and payments are shared across these views in the current tab. Reloading resets all changes. Account management is disabled in the demo.

To check a slot, choose **Instructor** in the role menu, select the instructor by name, then open **My lessons** and filter by date. Administrators can also open **Instructors → View schedule** on the instructor's row.

Run `node --test` from `frontend` to verify the mock data and workflows.

## Run locally

1. Copy `.env.example` to `.env.local` in this folder. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` to your Supabase project URL and publishable/anon key. Set `VITE_API_URL` to the Django server URL if different from `http://127.0.0.1:8000`. Never put the service-role key or database credentials in frontend environment variables.
2. Configure Django's Supabase settings and database as described in the project README. Add the frontend origin, such as `http://127.0.0.1:3000`, to `CORS_ALLOWED_ORIGINS`.
3. Start Django, then run:

   ```powershell
   cd frontend
   npm.cmd install
   npm.cmd run dev
   ```

   Open `http://127.0.0.1:3000`. Alternatively, run `npm.cmd run build` followed by `npm.cmd run preview` to serve the production build locally.

4. Open `/admin` to sign in with the administrator profile. Learners and instructors choose **Create account** at `/` or open `/register`. They select a role, enter their name and email, and choose a password of at least 12 characters. Registration signs them in immediately. Returning users sign in with their role, email and password.
5. No email confirmation or admin setup is required to register. To grant access to existing school data, verify the person, select **Link registration** on the matching record and enter the account code from their overview. Resetting a password revokes the previous session. Existing Supabase users can use **Link existing account** and sign in at `/existing`. Each Auth UUID can have one role. To transfer access, unlink the account first. Unlink before changing a linked email.
6. Ask an administrator to reset a school password. For Supabase accounts select **Forgot password?**. Configure the callback URLs and email delivery described in [deployment](../DEPLOYMENT.md). Use `http://127.0.0.1:3000/` and `http://127.0.0.1:3000/reset-password` for local development.

## Instructor assignments and lesson bookings

In **Lesson schedule → Add slot**, choose a learner to book the lesson immediately. Leave the learner empty to create an available slot. **Edit** and **Assign** can also book an available slot. If you pick a learner first, the form fills in their active primary instructor when possible.

The instructor dashboard lists primary learners and anyone with an upcoming booking with that instructor. **Lesson only** means the booking is visible without changing the primary instructor. Set the primary instructor under **Learners → Edit**. For a registered instructor to see their school records, verify their account code and use **Instructors → Link registration**.

## Learner dashboard

New learners can select an active course, choose a date and instructor from available times, and confirm **Enrol and book**. This adds the full course fee to the outstanding balance without taking payment. Failed bookings do not create enrolments. If the school has already enrolled you, have the school link your record before booking to avoid a duplicate enrolment. Once enrolled, **Book slot** uses your current course.

PostgreSQL must point to the same Supabase project as the frontend. SQLite is for isolated backend tests.
