-- =============================================================================
-- UniOffice (Thai University e-Office) — Idempotent Seed Data
-- Note: Demo users & sample PDF records are seeded via `python -m app.db_seed`.
-- =============================================================================

-- 1. University Faculties / Offices (6 หน่วยงานมหาวิทยาลัย)
INSERT INTO departments (code, name)
VALUES
    ('PRES', 'สำนักงานอธิการบดี'),
    ('FENG', 'คณะวิศวกรรมศาสตร์'),
    ('FSCI', 'คณะวิทยาศาสตร์และเทคโนโลยี'),
    ('REG',  'กองทะเบียนและประมวลผล'),
    ('FIN',  'กองคลังและพัสดุ'),
    ('OIT',  'สำนักวิทยบริการและเทคโนโลยีสารสนเทศ')
ON CONFLICT (code) DO NOTHING;

-- 2. University Leave Types (4 ประเภทการลาตามระเบียบมหาวิทยาลัย)
INSERT INTO leave_types (code, name, max_days_per_year, requires_document)
VALUES
    ('SICK',     'ลาป่วย',                        60, TRUE),
    ('PERSONAL', 'ลากิจส่วนตัว',                   45, FALSE),
    ('ANNUAL',   'ลาพักผ่อน',                      10, FALSE),
    ('OFFICIAL', 'ลาไปราชการ / อบรมสัมมนา',        30, TRUE)
ON CONFLICT (code) DO NOTHING;

-- 3. University Meeting Rooms (3 ห้องประชุมมหาวิทยาลัย)
INSERT INTO meeting_rooms (code, name, location, capacity, equipment, is_active)
VALUES
    ('ENG-301',  'ห้องประชุมคณะวิศวกรรมศาสตร์ ชั้น 3', 'อาคารวิศวกรรม 1 ชั้น 3',                20, '["โปรเจคเตอร์ 4K", "ระบบประชุมทางไกล", "ไวท์บอร์ด"]'::jsonb, TRUE),
    ('SCI-202',  'ห้องสัมมนา อาคารวิทยาศาสตร์',         'อาคารวิทยาศาสตร์และเทคโนโลยี ชั้น 2',   40, '["จอแสดงผลคู่", "เครื่องเสียงและไมโครโฟน", "ระบบบันทึกวิดีโอ"]'::jsonb, TRUE),
    ('PRES-501', 'ห้องประชุมสภามหาวิทยาลัย',            'อาคารสำนักงานอธิการบดี ชั้น 5',          30, '["ระบบประชุมทางไกล", "ไมโครโฟนประจำที่นั่ง", "จอ LED ขนาดใหญ่"]'::jsonb, TRUE)
ON CONFLICT (code) DO NOTHING;
