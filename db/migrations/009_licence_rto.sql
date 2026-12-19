BEGIN;

-- Tracks learner licence applications and important licence dates.
CREATE TABLE IF NOT EXISTS licence_applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES learners(id) ON DELETE RESTRICT,
    ll_number TEXT,
    ll_issue_date DATE,
    ll_expiry_date DATE,
    test_eligible_date DATE,
    status licence_status NOT NULL DEFAULT 'docs_pending',
    dl_number TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT licence_expiry_after_issue CHECK (
        ll_expiry_date IS NULL OR ll_issue_date IS NULL
        OR ll_expiry_date > ll_issue_date
    )
);

-- Stores RTO test appointments and attempts.
CREATE TABLE IF NOT EXISTS rto_tests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID NOT NULL REFERENCES licence_applications(id) ON DELETE RESTRICT,
    scheduled_at TIMESTAMPTZ NOT NULL,
    vehicle_id UUID REFERENCES vehicles(id) ON DELETE RESTRICT,
    attempt_no INT NOT NULL,
    result rto_result NOT NULL DEFAULT 'pending',
    remarks TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;