BEGIN;

-- Keeps updated_at current whenever a row is modified.
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

DO $$ DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'roles','permissions','users','enquiries','followups','learners',
        'learner_documents','guardians','courses','enrollments','vehicles',
        'vehicle_maintenance','instructors','instructor_shifts','instructor_leaves',
        'lessons','attendance','lesson_reports','learning_materials','mock_questions',
        'mock_attempts','skill_assessments','licence_applications','rto_tests',
        'payments','invoices','invoice_items','payroll_runs','payroll_lines',
        'notifications','audit_logs','settings'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS set_updated_at ON %I',
            table_name
        );
        EXECUTE format(
            'CREATE TRIGGER set_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()',
            table_name
        );
    END LOOP;
END $$;

-- Derives licence dates from the learner licence issue date.
CREATE OR REPLACE FUNCTION set_licence_dates()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.ll_issue_date IS NULL THEN
        NEW.test_eligible_date := NULL;
        NEW.ll_expiry_date := NULL;
    ELSE
        NEW.test_eligible_date := NEW.ll_issue_date + 30;
        NEW.ll_expiry_date := (NEW.ll_issue_date + INTERVAL '6 months')::date;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS set_licence_dates ON licence_applications;
CREATE TRIGGER set_licence_dates
BEFORE INSERT OR UPDATE ON licence_applications
FOR EACH ROW EXECUTE FUNCTION set_licence_dates();

-- Prevents active lessons from overlapping maintenance or instructor leave.
CREATE OR REPLACE FUNCTION check_lesson_blockers()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status NOT IN ('booked', 'attended', 'completed') THEN
        RETURN NEW;
    END IF;

    IF EXISTS (
        SELECT 1 FROM vehicle_maintenance vm
        WHERE vm.vehicle_id = NEW.vehicle_id
          AND tstzrange(vm.start_at, vm.end_at, '[)') && tstzrange(NEW.start_at, NEW.end_at, '[)')
    ) THEN
        RAISE EXCEPTION 'lesson overlaps vehicle maintenance'
            USING ERRCODE = '23P01';
    END IF;

    IF EXISTS (
        SELECT 1 FROM instructor_leaves il
        WHERE il.instructor_id = NEW.instructor_id
          AND tstzrange(il.from_at, il.to_at, '[)') && tstzrange(NEW.start_at, NEW.end_at, '[)')
    ) THEN
        RAISE EXCEPTION 'lesson overlaps instructor leave'
            USING ERRCODE = '23P01';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS check_lesson_blockers ON lessons;
CREATE TRIGGER check_lesson_blockers
BEFORE INSERT OR UPDATE ON lessons
FOR EACH ROW EXECUTE FUNCTION check_lesson_blockers();

-- Allows attendance only when the assigned instructor performs the scan.
CREATE OR REPLACE FUNCTION check_attendance_instructor()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    assigned_instructor UUID;
BEGIN
    SELECT l.instructor_id INTO assigned_instructor
    FROM lessons l WHERE l.id = NEW.lesson_id;

    IF assigned_instructor IS NULL THEN
        RAISE EXCEPTION 'attendance lesson not found';
    END IF;
    IF NEW.scanned_by <> assigned_instructor THEN
        RAISE EXCEPTION 'only the lesson assigned instructor can record attendance';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS check_attendance_instructor ON attendance;
CREATE TRIGGER check_attendance_instructor
BEFORE INSERT OR UPDATE ON attendance
FOR EACH ROW EXECUTE FUNCTION check_attendance_instructor();

-- Blocks bookings when an enrolment has no lessons remaining.
CREATE OR REPLACE FUNCTION check_lesson_capacity()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    remaining INT;
BEGIN
    SELECT e.lessons_total - e.lessons_used
    INTO remaining
    FROM enrollments e
    WHERE e.id = NEW.enrollment_id;

    IF remaining IS NULL THEN
        RAISE EXCEPTION 'lesson enrollment not found';
    END IF;
    IF remaining <= 0 THEN
        RAISE EXCEPTION 'enrollment has no lessons remaining';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS check_lesson_capacity ON lessons;
CREATE TRIGGER check_lesson_capacity
BEFORE INSERT ON lessons
FOR EACH ROW EXECUTE FUNCTION check_lesson_capacity();

-- Converts cancelled lessons to late_cancelled inside the cancellation window
-- and consumes one lesson only for a late cancellation.
CREATE OR REPLACE FUNCTION handle_lesson_cancellation()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    cancellation_hours NUMERIC;
    cancellation_setting JSONB;
BEGIN
    IF TG_OP = 'UPDATE'
       AND NEW.status IN ('cancelled', 'late_cancelled')
       AND OLD.status NOT IN ('cancelled', 'late_cancelled') THEN
        SELECT s.value INTO cancellation_setting
        FROM settings s WHERE s.key = 'cancellation_hours';

        IF cancellation_setting IS NOT NULL THEN
            BEGIN
                cancellation_hours := CASE
                    WHEN jsonb_typeof(cancellation_setting) = 'number'
                    THEN (cancellation_setting #>> '{}')::numeric
                    ELSE (cancellation_setting->>'cancellation_hours')::numeric
                END;
            EXCEPTION WHEN invalid_text_representation THEN
                cancellation_hours := 3;
            END;
        ELSE
            cancellation_hours := 3;
        END IF;

        IF NEW.start_at - now() < (cancellation_hours * INTERVAL '1 hour') THEN
            NEW.status := 'late_cancelled';
            NEW.cancelled_at := now();
            UPDATE enrollments
            SET lessons_used = lessons_used + 1,
                lessons_penalised = lessons_penalised + 1
            WHERE id = NEW.enrollment_id;
        ELSE
            NEW.status := 'cancelled';
            NEW.cancelled_at := now();
        END IF;
    ELSIF TG_OP = 'UPDATE'
          AND NEW.status IN ('cancelled', 'late_cancelled')
          AND OLD.status IN ('cancelled', 'late_cancelled')
          AND NEW.cancelled_at IS NULL THEN
        NEW.cancelled_at := now();
    END IF;

    IF TG_OP = 'INSERT' AND NEW.status = 'late_cancelled' THEN
        NEW.cancelled_at := COALESCE(NEW.cancelled_at, now());
        UPDATE enrollments
        SET lessons_used = lessons_used + 1,
            lessons_penalised = lessons_penalised + 1
        WHERE id = NEW.enrollment_id;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS handle_lesson_cancellation ON lessons;
CREATE TRIGGER handle_lesson_cancellation
BEFORE INSERT OR UPDATE ON lessons
FOR EACH ROW EXECUTE FUNCTION handle_lesson_cancellation();

COMMIT;