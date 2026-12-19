# Drivewise frontend

A React frontend for the existing Django API. It includes admin, instructor, and learner workspaces, plus a read-only preview with sample data.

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

4. Sign in with an existing Supabase email and password. The frontend determines the workspace by requesting the existing role-protected dashboard endpoints. The Supabase user must have a corresponding `profiles` row; instructors and learners must also have the matching `user_id` on their instructor or learner row. Account creation and linking are not exposed by the existing APIs.

The preview button does not require credentials and does not write data. Live bookings and account access require the configured backend and Supabase project. PostgreSQL is required for the backend's concurrent-booking guarantees.
