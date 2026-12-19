BEGIN;

-- 1. updated_at auto-maintenance on every table that has the column
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DO $$
DECLARE t text;
BEGIN
  FOR t IN
    SELECT table_name FROM information_schema.columns
    WHERE table_schema = 'public' AND column_name = 'updated_at'
  LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON %I', t, t);
    EXECUTE format(
      'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I
       FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
  END LOOP;
END $$;

-- 2. Block booking when the enrollment has no lessons left
CREATE OR REPLACE FUNCTION check_entitlement() RETURNS trigger AS $$
DECLARE remaining int;
BEGIN
  IF NEW.status = 'booked' THEN
    SELECT lessons_total - lessons_used INTO remaining
    FROM enrollments WHERE id = NEW.enrollment_id;
    IF remaining IS NULL OR remaining <= 0 THEN
      RAISE EXCEPTION 'No lessons remaining in this enrollment. Extra lessons must be billed first.';
    END IF;
  END IF;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_lessons_entitlement ON lessons;
CREATE TRIGGER trg_lessons_entitlement
  BEFORE INSERT ON lessons
  FOR EACH ROW EXECUTE FUNCTION check_entitlement();

-- 3. Lesson cannot overlap vehicle maintenance or instructor leave
CREATE OR REPLACE FUNCTION check_lesson_availability() RETURNS trigger AS $$
BEGIN
  IF NEW.status NOT IN ('booked','attended','completed') THEN
    RETURN NEW;
  END IF;
  IF EXISTS (SELECT 1 FROM vehicle_maintenance m
             WHERE m.vehicle_id = NEW.vehicle_id
               AND tstzrange(m.start_at, m.end_at) && tstzrange(NEW.start_at, NEW.end_at)) THEN
    RAISE EXCEPTION 'Vehicle is under maintenance during this time.';
  END IF;
  IF EXISTS (SELECT 1 FROM instructor_leaves l
             WHERE l.instructor_id = NEW.instructor_id
               AND tstzrange(l.from_at, l.to_at) && tstzrange(NEW.start_at, NEW.end_at)) THEN
    RAISE EXCEPTION 'Instructor is on leave during this time.';
  END IF;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_lessons_availability ON lessons;
CREATE TRIGGER trg_lessons_availability
  BEFORE INSERT OR UPDATE OF start_at, end_at, vehicle_id, instructor_id, status ON lessons
  FOR EACH ROW EXECUTE FUNCTION check_lesson_availability();

-- 4. QR attendance: only the assigned instructor, marks lesson attended, consumes a lesson
CREATE OR REPLACE FUNCTION on_attendance_insert() RETURNS trigger AS $$
DECLARE l lessons%ROWTYPE;
BEGIN
  SELECT * INTO l FROM lessons WHERE id = NEW.lesson_id FOR UPDATE;
  IF l.instructor_id <> NEW.scanned_by AND NEW.method = 'qr' THEN
    RAISE EXCEPTION 'Only the assigned instructor can scan attendance for this lesson.';
  END IF;
  IF l.status <> 'booked' THEN
    RAISE EXCEPTION 'Lesson is not in booked status (current: %).', l.status;
  END IF;
  UPDATE lessons SET status = 'attended' WHERE id = NEW.lesson_id;
  UPDATE enrollments SET lessons_used = lessons_used + 1 WHERE id = l.enrollment_id;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_attendance_insert ON attendance;
CREATE TRIGGER trg_attendance_insert
  BEFORE INSERT ON attendance
  FOR EACH ROW EXECUTE FUNCTION on_attendance_insert();

-- 5. Late cancellation consumes a lesson (fires once, on the status change only)
CREATE OR REPLACE FUNCTION on_late_cancel() RETURNS trigger AS $$
BEGIN
  IF NEW.status = 'late_cancelled' AND OLD.status IS DISTINCT FROM 'late_cancelled' THEN
    UPDATE enrollments
       SET lessons_used = lessons_used + 1,
           lessons_penalised = lessons_penalised + 1
     WHERE id = NEW.enrollment_id;
  END IF;
  RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_lessons_late_cancel ON lessons;
CREATE TRIGGER trg_lessons_late_cancel
  AFTER UPDATE OF status ON lessons
  FOR EACH ROW EXECUTE FUNCTION on_late_cancel();

-- 6. cancel_lesson(): decides cancelled vs late_cancelled from the settings table
CREATE OR REPLACE FUNCTION cancel_lesson(p_lesson_id uuid) RETURNS lesson_status AS $$
DECLARE
  l lessons%ROWTYPE;
  hrs numeric;
  new_status lesson_status;
BEGIN
  SELECT * INTO l FROM lessons WHERE id = p_lesson_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Lesson not found.'; END IF;
  IF l.status <> 'booked' THEN
    RAISE EXCEPTION 'Only booked lessons can be cancelled (current: %).', l.status;
  END IF;
  SELECT COALESCE((value #>> '{}')::numeric, 3) INTO hrs FROM settings WHERE key = 'cancellation_hours';
  hrs := COALESCE(hrs, 3);
  IF now() > l.start_at - make_interval(hours => hrs::int) THEN
    new_status := 'late_cancelled';
  ELSE
    new_status := 'cancelled';
  END IF;
  UPDATE lessons SET status = new_status, cancelled_at = now() WHERE id = p_lesson_id;
  RETURN new_status;
END $$ LANGUAGE plpgsql;

-- 7. Generic audit trigger for sensitive tables
CREATE OR REPLACE FUNCTION audit_row() RETURNS trigger AS $$
BEGIN
  INSERT INTO audit_logs (action, entity, entity_id, before, after)
  VALUES (
    TG_OP, TG_TABLE_NAME,
    COALESCE((to_jsonb(NEW)->>'id'), (to_jsonb(OLD)->>'id'))::uuid,
    CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE to_jsonb(OLD) END,
    CASE WHEN TG_OP = 'DELETE' THEN NULL ELSE to_jsonb(NEW) END
  );
  RETURN COALESCE(NEW, OLD);
END $$ LANGUAGE plpgsql;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['payments','attendance','learners','invoices']
  LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_audit ON %I', t, t);
    EXECUTE format(
      'CREATE TRIGGER trg_%I_audit AFTER INSERT OR UPDATE OR DELETE ON %I
       FOR EACH ROW EXECUTE FUNCTION audit_row()', t, t);
  END LOOP;
END $$;

COMMIT;