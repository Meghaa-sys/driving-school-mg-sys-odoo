# Production deployment

This repository includes a Docker Compose deployment: an Nginx container serves the built frontend and proxies `/api/` to a private Gunicorn/Django container. The backend uses the existing Supabase PostgreSQL database and Supabase Auth. No production services are created or deployed automatically.

## Prepare

1. Use a host with Docker and Compose, a domain, and an HTTPS reverse proxy or load balancer. The supplied Nginx container listens on **127.0.0.1:8080** on that host. Configure your HTTPS proxy to forward to that address and redirect HTTP to HTTPS. Do not expose port 8080 publicly or expose the backend container: the internal proxy tells Django that requests use HTTPS.
2. Copy `.env.production.example` to `.env.production` on the host. Restrict file access. Fill in the domain, a unique `DJANGO_SECRET_KEY` of at least 50 characters, and the Supabase session-pooler database host, user and password. Set the Supabase URL and publishable/anon key for the frontend. Match `SUPABASE_JWT_ALGORITHM` to the active Auth signing key; legacy HS256 additionally needs the JWT signing secret. The database password, Django secret, JWT secret and service-role key must never go in a `VITE_` variable or frontend bundle.
3. Set `ALLOWED_HOSTS` to the actual public hostname, without scheme or port. This setup uses same-origin `/api/` requests and does not require cross-origin browser access. Use the same Supabase project for the frontend and backend.
4. Run migrations using the table owner in the Supabase public schema. Migration 0002 enables RLS and revokes public and browser access to the school and Django tables. The backend requires read access to the user and session fields referenced in `school/accounts.py` and `school/authentication.py`. Use a private backend connection. Production CORS is same origin only.
5. In Supabase Auth, enable email sign-up and confirmation, configure production SMTP, set a server-side minimum password length of at least 12, review rate limits, and set the Site URL to the public HTTPS origin. Allow the exact URLs `https://YOUR_HOST/` and `https://YOUR_HOST/reset-password` for confirmation and recovery. Keep local callback URLs in a separate development project. Use the standard confirmation link templates. Complete PKCE email links in the same browser that requested them. If using a custom Supabase domain, update the Nginx connect-src policy.
6. Keep HSTS subdomains and preload disabled until every subdomain supports HTTPS and the domain owner opts in. Configure the TLS proxy to avoid logging callback query strings.

## Start

From the repository directory on the host:

```sh
docker compose --env-file .env.production build
docker compose --env-file .env.production run --rm backend python manage.py migrate
docker compose --env-file .env.production up -d
```

The migration command must be run once per deployment before starting the new version. If application tables were created manually, reconcile the Django migration history before running it; do not blindly fake migrations or recreate tables.

Create a Supabase Auth user and link its UUID to a Django profile. To create the first admin:

```sh
docker compose --env-file .env.production run --rm backend \
  python manage.py create_admin_profile <auth-user-uuid> "Admin Name" admin@example.com
```

Sign in at `/admin`. Instructors and learners register at `/` and verify their email. Confirm the person and email on the correct school record, then select **Link account**. To revoke access use **Deactivate** or **Unlink account**. Unlinking preserves the Supabase login and the school record. Use **Sign out** to close the current session. A successful password reset requests sign-out across devices.

Before launch, test confirmation and recovery emails with an external mailbox, reject an incorrect role, and verify each dashboard with a linked account. Test deactivation while signed in and check that the next request is denied. Test logout and reload.

After DNS and HTTPS are configured, open the public URL, sign in with a real role-linked user, and check each applicable workspace and booking flow. The `/healthz` endpoint checks that Nginx is serving; it does not check the database or Supabase. Review container logs with `docker compose --env-file .env.production logs -f` and arrange external monitoring, database backups, and a restore test.

The frontend configuration is embedded at build time. Rebuild the frontend when its Supabase URL or publishable key changes. Configure HTTPS and HSTS at the public proxy for the whole site; Django sets HSTS on API responses. Do not enable HSTS until HTTPS is correctly configured for the domain.

The supplied configuration has not been deployed or verified against a live Supabase project. Run a PostgreSQL-backed concurrent booking test and a live authentication test before production use.
