BEGIN;

-- Stores learner enquiries and their sales progression.
CREATE TABLE IF NOT EXISTS enquiries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source enquiry_source NOT NULL,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    vehicle_pref vehicle_pref NOT NULL,
    has_learner_licence BOOLEAN NOT NULL DEFAULT false,
    preferred_timing TEXT,
    pickup_location TEXT,
    stage enquiry_stage NOT NULL DEFAULT 'new',
    assigned_staff_id UUID REFERENCES users(id) ON DELETE RESTRICT,
    converted_learner_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Stores scheduled follow-up actions for enquiries.
CREATE TABLE IF NOT EXISTS followups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    enquiry_id UUID NOT NULL REFERENCES enquiries(id) ON DELETE CASCADE,
    due_at TIMESTAMPTZ NOT NULL,
    note TEXT,
    done BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Stores learner profiles linked to authenticated users.
CREATE TABLE IF NOT EXISTS learners (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE RESTRICT,
    learner_code TEXT NOT NULL UNIQUE,
    dob DATE,
    gender gender,
    address TEXT,
    emergency_contact_name TEXT,
    emergency_contact_phone TEXT,
    photo_url TEXT,
    qr_token TEXT NOT NULL UNIQUE,
    preferred_instructor_gender gender,
    pickup_address TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

DO $$ BEGIN
    ALTER TABLE enquiries
        ADD CONSTRAINT enquiries_converted_learner_fk
        FOREIGN KEY (converted_learner_id) REFERENCES learners(id) ON DELETE RESTRICT;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- Stores learner identity and eligibility documents.
CREATE TABLE IF NOT EXISTS learner_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES learners(id) ON DELETE RESTRICT,
    doc_type doc_type NOT NULL,
    file_url TEXT NOT NULL,
    verified_by UUID REFERENCES users(id) ON DELETE RESTRICT,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Links guardians or parents to learner accounts.
CREATE TABLE IF NOT EXISTS guardians (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    learner_id UUID NOT NULL REFERENCES learners(id) ON DELETE RESTRICT,
    relation TEXT,
    can_view_fees BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;