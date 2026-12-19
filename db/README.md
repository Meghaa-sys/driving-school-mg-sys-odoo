# FirstGear PostgreSQL database

The schema targets PostgreSQL 16 on Neon and uses plain SQL migrations.

## Apply migrations

Set `DATABASE_URL` in `.env`, load it in your shell, then run:

```bash
db/scripts/migrate.sh
```

## Reset the database

This drops and recreates the `public` schema, then applies every migration:

```bash
db/scripts/reset.sh
```