BEGIN;

CREATE INDEX IF NOT EXISTS enquiries_assigned_staff_idx ON enquiries(assigned_staff_id);
CREATE INDEX IF NOT EXISTS enquiries_stage_idx ON enquiries(stage);
CREATE INDEX IF NOT EXISTS followups_due_idx ON followups(due_at) WHERE done = false;
CREATE INDEX IF NOT EXISTS learners_user_idx ON learners(user_id);
CREATE INDEX IF NOT EXISTS enrollments_learner_idx ON enrollments(learner_id);
CREATE INDEX IF NOT EXISTS enrollments_status_idx ON enrollments(status);
CREATE INDEX IF NOT EXISTS lessons_enrollment_idx ON lessons(enrollment_id);
CREATE INDEX IF NOT EXISTS lessons_learner_idx ON lessons(learner_id);
CREATE INDEX IF NOT EXISTS lessons_instructor_start_idx ON lessons(instructor_id, start_at);
CREATE INDEX IF NOT EXISTS lessons_vehicle_start_idx ON lessons(vehicle_id, start_at);
CREATE INDEX IF NOT EXISTS instructor_leaves_instructor_idx ON instructor_leaves(instructor_id, from_at, to_at);
CREATE INDEX IF NOT EXISTS vehicle_maintenance_vehicle_idx ON vehicle_maintenance(vehicle_id, start_at, end_at);
CREATE INDEX IF NOT EXISTS payments_learner_idx ON payments(learner_id);
CREATE INDEX IF NOT EXISTS invoices_learner_idx ON invoices(learner_id);
CREATE INDEX IF NOT EXISTS notifications_pending_idx ON notifications(send_at) WHERE status = 'queued';
CREATE INDEX IF NOT EXISTS audit_logs_entity_idx ON audit_logs(entity, entity_id);

COMMIT;