BEGIN;

-- Stores scheduled and completed driving lessons.
CREATE TABLE IF NOT EXISTS lessons (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enrollment_id UUID NOT NULL REFERENCES enrollments(id) ON DELETE RESTRICT,
    learner_id UUID NOT NULL REFERENCES learners(id) ON DELETE RESTRICT,
    instructor_id UUID NOT NULL REFERENCES instructors(id) ON DELETE RESTRICT,
    vehicle_id UUID NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    type lesson_type NOT NULL,
    home_pickup BOOLEAN NOT NULL DEFAULT false,
    status lesson_status NOT NULL DEFAULT 'booked',
    cancelled_at TIMESTAMPTZ,
    reminder_sent BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT lessons_time CHECK (end_at > start_at),
    CONSTRAINT lessons_business_hours CHECK (
        (start_at AT TIME ZONE 'Asia/Kolkata')::time >= TIME '06:00'
        AND (end_at AT TIME ZONE 'Asia/Kolkata')::time <= TIME '20:00'
    )
);

DO $$ BEGIN
    ALTER TABLE lessons ADD CONSTRAINT lessons_instructor_no_overlap
        EXCLUDE USING gist (
            instructor_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        ) WHERE (status IN ('booked', 'attended', 'completed'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    ALTER TABLE lessons ADD CONSTRAINT lessons_vehicle_no_overlap
        EXCLUDE USING gist (
            vehicle_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        ) WHERE (status IN ('booked', 'attended', 'completed'));
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- Records who and how each lesson attendance was captured.
CREATE TABLE IF NOT EXISTS attendance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_id UUID NOT NULL UNIQUE REFERENCES lessons(id) ON DELETE RESTRICT,
    scanned_by UUID NOT NULL REFERENCES instructors(id) ON DELETE RESTRICT,
    scanned_at TIMESTAMPTZ NOT NULL,
    method attendance_method NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Stores an instructor's post-lesson report.
CREATE TABLE IF NOT EXISTS lesson_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_id UUID NOT NULL REFERENCES lessons(id) ON DELETE RESTRICT,
    topics_practised TEXT,
    rating SMALLINT CHECK (rating BETWEEN 1 AND 5),
    observation TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;