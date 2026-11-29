-- =============================================================================
-- E-Office System — Idempotent Seed Data (Departments, Leave Types, Rooms)
-- Note: Demo users are seeded via `python -m app.db_seed` using real bcrypt hashes.
-- =============================================================================

-- 1. Default Departments
INSERT INTO departments (code, name)
VALUES
    ('IT',  'Information Technology'),
    ('ENG', 'Engineering'),
    ('HR',  'Human Resources'),
    ('FIN', 'Finance & Accounting')
ON CONFLICT (code) DO NOTHING;

-- 2. Default Leave Types
INSERT INTO leave_types (code, name, max_days_per_year, requires_document)
VALUES
    ('ANNUAL',   'Annual Leave',   10, FALSE),
    ('SICK',     'Sick Leave',     30, TRUE),
    ('PERSONAL', 'Personal Leave',  6, FALSE)
ON CONFLICT (code) DO NOTHING;

-- 3. Sample Meeting Rooms
INSERT INTO meeting_rooms (code, name, location, capacity, equipment, is_active)
VALUES
    ('MR-A', 'Conference Room A',   'Building 1, Floor 3', 12, '["Projector", "Whiteboard", "Video Conferencing"]'::jsonb, TRUE),
    ('MR-B', 'Meeting Room B',      'Building 1, Floor 3',  6, '["TV Display", "Whiteboard"]'::jsonb, TRUE),
    ('MR-C', 'Executive Boardroom', 'Building 1, Floor 5', 20, '["4K Projector", "Video Conferencing", "Audio System"]'::jsonb, TRUE)
ON CONFLICT (code) DO NOTHING;
