# Deploy First Gear

Serve the React build and Django API under one HTTPS origin. The repository includes a Gunicorn dependency and production Django settings. Supply your own static host and HTTPS proxy.

## Configure the deployment

1. Install the backend in a Linux virtual environment with `python -m pip install -r requirements-production.txt`. Set `DJANGO_SETTINGS_MODULE=config.settings_production` in the backend service and migration job.
2. Use [.env.production.example](.env.production.example) as a list of settings. Inject the values through the host environment. Django does not automatically load a file named `.env.production`. Set a random Django secret of at least 50 characters, an explicit public hostname without a scheme or port, and the Supabase database connection details. Use the same Supabase project for both services. Match the JWT signing algorithm to the project and supply the signing secret only for HS256.
3. For the frontend build, supply only the public `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`. Leave `VITE_API_URL` empty for same-origin requests. Build in a clean checkout without a development `frontend/.env.local`. Never include database credentials, service-role keys or signing secrets in a browser build.
4. Configure Supabase Auth with email confirmation, SMTP, a minimum password length of 12 and the production Site URL. Allow the exact callbacks `https://YOUR_HOST/` and `https://YOUR_HOST/reset-password`. Complete email links in the initiating browser.

## Prepare PostgreSQL

Back up existing data. Run the following from the repository root using the schema owner's database credentials in a separate migration job before starting the new version.

```sh
python manage.py migrate --noinput
python manage.py check --deploy
```

For existing deployments, migration 0005 adds a nullable payment reference and a history index. Do not run the fresh database snapshot against an existing database.

Migration 0006 adds school-managed passwords for instructors and learners. On an existing installation with the dedicated runtime role, grant it access once after migration 0006 as the schema owner.

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON public.school_logins TO firstgear_app;
CREATE POLICY firstgear_runtime ON public.school_logins TO firstgear_app USING (true) WITH CHECK (true);
```

For the first deployment, provision a dedicated login named `firstgear_app` with a generated password and no elevated privileges. Run [deploy/runtime.sql](deploy/runtime.sql) once as the trusted schema owner after migrations. It grants application table access and installs the two identity checks used by production. Keep `firstgear_private` outside the schemas exposed by the Data API. Use the runtime login and password for the web service, with the appropriate pooler username if applicable. Keep the schema owner's credentials separate.

Create a confirmed Supabase Auth user. With production settings and the runtime connection, link the first administrator using the actual user UUID, name and email.

```sh
python manage.py create_admin_profile AUTH_USER_UUID "Admin Name" admin@example.com
```

## Build and serve

```sh
npm --prefix frontend ci
npm --prefix frontend run build
gunicorn config.wsgi:application --bind 127.0.0.1:8000
```

Serve `frontend/dist/` as static files. Route `/api/` to Gunicorn with the original host and path. For frontend routes including `/admin` and `/reset-password`, fall back to `index.html`. Keep Gunicorn private. Have the trusted proxy redirect HTTP to HTTPS and overwrite `X-Forwarded-Proto` with `https` on secure requests. Exclude callback query strings and authorization headers from logs.

Django's deployment check warns about subdomain HSTS and preload by default. Set `HSTS_INCLUDE_SUBDOMAINS=True` only once every subdomain supports HTTPS. Leave `HSTS_PRELOAD` disabled unless the domain owner has chosen preload.

## Verify before launch

Check that unauthenticated requests to `/api/me/` return 401. Test admin sign-in at `/admin`, learner and instructor self-registration at `/register`, direct sign-in at `/`, school record linking, Supabase recovery, role restrictions, deactivation and logout. Verify a lesson booking, completion and payment history with test records. Confirm backups and test restoration before admitting real users.
