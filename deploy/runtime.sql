-- Run once AFTER Django migrations as the trusted schema owner in Supabase.
-- Pre-create firstgear_app as a dedicated LOGIN with a securely provisioned password.
BEGIN;
GRANT USAGE ON SCHEMA public TO firstgear_app;
GRANT SELECT, INSERT, UPDATE ON public.courses, public.instructors, public.learners TO firstgear_app;
GRANT SELECT, INSERT, DELETE ON public.profiles TO firstgear_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.school_logins TO firstgear_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.lesson_slots, public.learner_insights TO firstgear_app;
GRANT SELECT, INSERT ON public.payments TO firstgear_app;
GRANT SELECT ON public.django_migrations TO firstgear_app;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['courses','learners','instructors','profiles','payments',
                            'lesson_slots','learner_insights','school_logins','django_migrations']
  LOOP
    EXECUTE format('CREATE POLICY firstgear_runtime ON public.%I TO firstgear_app USING (true) WITH CHECK (true)', t);
  END LOOP;
END $$;

-- Only expose the two identity checks used by Django. Keep this schema private.
CREATE SCHEMA firstgear_private;
REVOKE ALL ON SCHEMA firstgear_private FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA firstgear_private TO firstgear_app;
CREATE FUNCTION firstgear_private.confirmed_user(address text)
RETURNS SETOF uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT id FROM auth.users WHERE lower(email) = lower(address)
    AND email_confirmed_at IS NOT NULL AND deleted_at IS NULL AND NOT is_anonymous
    AND (banned_until IS NULL OR banned_until <= now()) LIMIT 2
$$;
CREATE FUNCTION firstgear_private.active_session(uid uuid, sid uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT EXISTS (
    SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
    WHERE s.id = sid AND s.user_id = uid AND (s.not_after IS NULL OR s.not_after > now())
      AND u.email_confirmed_at IS NOT NULL AND u.deleted_at IS NULL AND NOT u.is_anonymous
      AND (u.banned_until IS NULL OR u.banned_until <= now())
  )
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA firstgear_private FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA firstgear_private TO firstgear_app;
COMMIT;
