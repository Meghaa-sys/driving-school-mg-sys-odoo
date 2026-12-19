BEGIN;

-- Calendar and dashboard hot paths
CREATE INDEX IF NOT EXISTS idx_lessons_instructor_start ON lessons (instructor_id, start_at);
CREATE INDEX IF NOT EXISTS idx_lessons_vehicle_start    ON lessons (vehicle_id, start_at);
CREATE INDEX IF NOT EXISTS idx_lessons_learner          ON lessons (learner_id);
CREATE INDEX IF NOT EXISTS idx_lessons_enrollment       ON lessons (enrollment_id);
CREATE INDEX IF NOT EXISTS idx_lessons_status_start     ON lessons (status, start_at);

CREATE INDEX IF NOT EXISTS idx_payments_learner         ON payments (learner_id);
CREATE INDEX IF NOT EXISTS idx_payments_enrollment      ON payments (enrollment_id);
CREATE INDEX IF NOT EXISTS idx_enquiries_stage          ON enquiries (stage);
CREATE INDEX IF NOT EXISTS idx_enquiries_staff          ON enquiries (assigned_staff_id);
CREATE INDEX IF NOT EXISTS idx_followups_enquiry_due    ON followups (enquiry_id, due_at);
CREATE INDEX IF NOT EXISTS idx_enrollments_learner      ON enrollments (learner_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_course       ON enrollments (course_id);
CREATE INDEX IF NOT EXISTS idx_skill_learner            ON skill_assessments (learner_id, skill);
CREATE INDEX IF NOT EXISTS idx_notifications_queue      ON notifications (status, send_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user       ON notifications (user_id);

-- Remaining foreign keys
CREATE INDEX IF NOT EXISTS idx_users_role               ON users (role_id);
CREATE INDEX IF NOT EXISTS idx_docs_learner             ON learner_documents (learner_id);
CREATE INDEX IF NOT EXISTS idx_guardians_learner        ON guardians (learner_id);
CREATE INDEX IF NOT EXISTS idx_maint_vehicle            ON vehicle_maintenance (vehicle_id);
CREATE INDEX IF NOT EXISTS idx_shifts_instructor        ON instructor_shifts (instructor_id);
CREATE INDEX IF NOT EXISTS idx_leaves_instructor        ON instructor_leaves (instructor_id, from_at);
CREATE INDEX IF NOT EXISTS idx_mock_attempts_learner    ON mock_attempts (learner_id);
CREATE INDEX IF NOT EXISTS idx_rto_application          ON rto_tests (application_id);
CREATE INDEX IF NOT EXISTS idx_invoices_learner         ON invoices (learner_id);
CREATE INDEX IF NOT EXISTS idx_invoice_items_invoice    ON invoice_items (invoice_id);
CREATE INDEX IF NOT EXISTS idx_payroll_lines_run        ON payroll_lines (run_id);
CREATE INDEX IF NOT EXISTS idx_audit_entity             ON audit_logs (entity, entity_id);

COMMIT;