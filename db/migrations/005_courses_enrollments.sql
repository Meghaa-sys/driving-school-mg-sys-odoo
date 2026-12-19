BEGIN;

-- Defines driving courses and their lesson entitlements.
CREATE TABLE IF NOT EXISTS courses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    vehicle_category vehicle_category NOT NULL,
    fee NUMERIC(10,2) NOT NULL,
    lesson_count INT NOT NULL,
    lesson_minutes INT NOT NULL,
    simulator_sessions INT NOT NULL DEFAULT 0,
    includes_licence_service BOOLEAN NOT NULL DEFAULT false,
    extra_lesson_rate NUMERIC(10,2) NOT NULL DEFAULT 450,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Tracks learner enrolment, lesson use, and remaining balance.
CREATE TABLE IF NOT EXISTS enrollments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES learners(id) ON DELETE RESTRICT,
    course_id UUID NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    start_date DATE NOT NULL,
    lessons_total INT NOT NULL,
    lessons_used INT NOT NULL DEFAULT 0,
    lessons_penalised INT NOT NULL DEFAULT 0,
    status enrollment_status NOT NULL DEFAULT 'active',
    fee_total NUMERIC NOT NULL,
    balance_due NUMERIC NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT enrollments_lesson_counts CHECK (lessons_used >= 0 AND lessons_penalised >= 0),
    CONSTRAINT enrollments_penalty_limit CHECK (lessons_penalised <= lessons_used)
);

COMMIT;