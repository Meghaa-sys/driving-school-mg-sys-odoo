# First Gear frontend

A React frontend for the existing Django API. It includes admin, instructor, and learner workspaces.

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

4. Open `/admin` to sign in with the administrator profile. Instructors and learners use `/`. New users select **Create account**, register with their school email and confirm the email in the same browser.
5. The administrator checks the record email and selects **Link account** in the instructor or learner list. Registration alone grants no access. Each Auth UUID can have one role. To transfer access, unlink the account first. Unlink before changing a linked email.
6. Select **Forgot password?** on either sign-in page for recovery. Configure the callback URLs and email delivery described in [deployment](../DEPLOYMENT.md). Use `http://127.0.0.1:3000/` and `http://127.0.0.1:3000/reset-password` for local development.

PostgreSQL must point to the same Supabase project as the frontend. SQLite is for isolated backend tests.
