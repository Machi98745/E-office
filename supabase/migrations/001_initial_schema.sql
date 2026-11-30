-- =============================================================================
-- UniOffice (Thai University e-Office System) — PostgreSQL / Supabase Schema
-- Migration: 001_initial_schema.sql (12 Tables)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- -----------------------------------------------------------------------------
-- Shared trigger function: automatically keep updated_at current
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 1. departments (คณะ / สำนัก / กอง / หน่วยงาน)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS departments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code        VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- 2. users
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT         NOT NULL,
    full_name     VARCHAR(255) NOT NULL,
    job_title     VARCHAR(150),
    role          VARCHAR(20)  NOT NULL DEFAULT 'STAFF',
    department_id UUID         REFERENCES departments(id) ON DELETE SET NULL,
    manager_id    UUID         REFERENCES users(id) ON DELETE SET NULL,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    supabase_uid  UUID         UNIQUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_users_role CHECK (role IN ('ADMIN', 'MANAGER', 'STAFF')),
    CONSTRAINT chk_users_email_lowercase CHECK (email = LOWER(email)),
    CONSTRAINT chk_users_not_self_manager CHECK (manager_id IS NULL OR manager_id <> id)
);

CREATE INDEX IF NOT EXISTS idx_users_department_id ON users (department_id);
CREATE INDEX IF NOT EXISTS idx_users_manager_id    ON users (manager_id);
CREATE INDEX IF NOT EXISTS idx_users_role          ON users (role);
CREATE INDEX IF NOT EXISTS idx_users_is_active     ON users (is_active);

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 3. refresh_tokens
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  VARCHAR(128) NOT NULL UNIQUE,
    expires_at  TIMESTAMPTZ  NOT NULL,
    revoked_at  TIMESTAMPTZ,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user_id    ON refresh_tokens (user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires_at ON refresh_tokens (expires_at);

-- -----------------------------------------------------------------------------
-- 4. document_sequences
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS document_sequences (
    id          SERIAL PRIMARY KEY,
    doc_type    VARCHAR(20) NOT NULL,
    year        INT         NOT NULL,
    last_number INT         NOT NULL DEFAULT 0,
    CONSTRAINT chk_document_sequences_doc_type CHECK (doc_type IN ('INCOMING', 'OUTGOING', 'INTERNAL')),
    CONSTRAINT chk_document_sequences_year     CHECK (year >= 2000 AND year <= 9999),
    CONSTRAINT chk_document_sequences_last_num CHECK (last_number >= 0),
    CONSTRAINT uq_document_sequences_type_year UNIQUE (doc_type, year)
);

-- -----------------------------------------------------------------------------
-- Atomic Thai Buddhist-Era (พ.ศ.) document number generator:
--   INCOMING -> รับ-2569-0001
--   OUTGOING -> ส่ง-2569-0001
--   INTERNAL -> ภายใน-2569-0001
-- Converts AD year (< 2400) to Buddhist Era (+543) automatically.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION next_document_number(p_doc_type VARCHAR, p_year INT)
RETURNS VARCHAR
LANGUAGE plpgsql
AS $$
DECLARE
    v_type    VARCHAR(20);
    v_prefix  VARCHAR(20);
    v_be_year INT;
    v_next    INT;
BEGIN
    v_type := UPPER(TRIM(p_doc_type));

    CASE v_type
        WHEN 'INCOMING' THEN v_prefix := 'รับ';
        WHEN 'OUTGOING' THEN v_prefix := 'ส่ง';
        WHEN 'INTERNAL' THEN v_prefix := 'ภายใน';
        ELSE
            RAISE EXCEPTION 'Invalid doc_type: %. Expected INCOMING, OUTGOING, or INTERNAL.', p_doc_type;
    END CASE;

    v_be_year := CASE WHEN p_year < 2400 THEN p_year + 543 ELSE p_year END;

    INSERT INTO document_sequences (doc_type, year, last_number)
    VALUES (v_type, v_be_year, 1)
    ON CONFLICT (doc_type, year)
    DO UPDATE SET last_number = document_sequences.last_number + 1
    RETURNING last_number INTO v_next;

    RETURN v_prefix || '-' || v_be_year::TEXT || '-' || LPAD(v_next::TEXT, 4, '0');
END;
$$;

-- -----------------------------------------------------------------------------
-- 5. documents (หนังสือราชการ / สารบรรณอิเล็กทรอนิกส์)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS documents (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_number         VARCHAR(50)  NOT NULL UNIQUE,
    official_book_no   VARCHAR(100),
    doc_type           VARCHAR(20)  NOT NULL,
    title              VARCHAR(255) NOT NULL,
    description        TEXT,
    priority           VARCHAR(20)  NOT NULL DEFAULT 'NORMAL',
    confidentiality    VARCHAR(20)  NOT NULL DEFAULT 'NORMAL',
    status             VARCHAR(30)  NOT NULL DEFAULT 'DRAFT',
    file_url           TEXT,
    sender_id          UUID         NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    from_department_id UUID         REFERENCES departments(id) ON DELETE SET NULL,
    to_department_id   UUID         REFERENCES departments(id) ON DELETE SET NULL,
    external_org       VARCHAR(255),
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_documents_doc_type        CHECK (doc_type IN ('INCOMING', 'OUTGOING', 'INTERNAL')),
    CONSTRAINT chk_documents_priority        CHECK (priority IN ('NORMAL', 'URGENT', 'VERY_URGENT', 'CRITICAL')),
    CONSTRAINT chk_documents_confidentiality CHECK (confidentiality IN ('NORMAL', 'CONFIDENTIAL', 'SECRET')),
    CONSTRAINT chk_documents_status          CHECK (status IN ('DRAFT', 'SENT', 'PENDING_APPROVAL', 'RECEIVED', 'COMPLETED', 'REJECTED', 'ARCHIVED'))
);

CREATE INDEX IF NOT EXISTS idx_documents_doc_type           ON documents (doc_type);
CREATE INDEX IF NOT EXISTS idx_documents_status             ON documents (status);
CREATE INDEX IF NOT EXISTS idx_documents_sender_id          ON documents (sender_id);
CREATE INDEX IF NOT EXISTS idx_documents_from_department_id ON documents (from_department_id);
CREATE INDEX IF NOT EXISTS idx_documents_to_department_id   ON documents (to_department_id);
CREATE INDEX IF NOT EXISTS idx_documents_created_at         ON documents (created_at DESC);

DROP TRIGGER IF EXISTS trg_documents_updated_at ON documents;
CREATE TRIGGER trg_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 6. document_recipients
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS document_recipients (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id       UUID        NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    recipient_user_id UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status            VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    note              TEXT,
    action_at         TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_document_recipients_status CHECK (status IN ('PENDING', 'READ', 'ACKNOWLEDGED', 'FORWARDED')),
    CONSTRAINT uq_document_recipients_doc_user UNIQUE (document_id, recipient_user_id)
);

CREATE INDEX IF NOT EXISTS idx_document_recipients_document_id ON document_recipients (document_id);
CREATE INDEX IF NOT EXISTS idx_document_recipients_user_id     ON document_recipients (recipient_user_id);
CREATE INDEX IF NOT EXISTS idx_document_recipients_status      ON document_recipients (status);

-- -----------------------------------------------------------------------------
-- 7. document_endorsements (เกษียณหนังสือและเสนอลงนามหลายลำดับขั้น)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS document_endorsements (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id  UUID         NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    step_order   INT          NOT NULL,
    signer_id    UUID         NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    signer_title VARCHAR(150),
    action       VARCHAR(30)  NOT NULL DEFAULT 'PENDING',
    comment      TEXT,
    acted_at     TIMESTAMPTZ,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_document_endorsements_step_order CHECK (step_order >= 1),
    CONSTRAINT chk_document_endorsements_action     CHECK (action IN ('PENDING', 'ENDORSED', 'APPROVED', 'REJECTED', 'RETURNED')),
    CONSTRAINT uq_document_endorsements_doc_step    UNIQUE (document_id, step_order)
);

CREATE INDEX IF NOT EXISTS idx_document_endorsements_document_id ON document_endorsements (document_id);
CREATE INDEX IF NOT EXISTS idx_document_endorsements_signer_id   ON document_endorsements (signer_id);
CREATE INDEX IF NOT EXISTS idx_document_endorsements_action      ON document_endorsements (action);

-- -----------------------------------------------------------------------------
-- 8. leave_types
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leave_types (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code              VARCHAR(50)  NOT NULL UNIQUE,
    name              VARCHAR(255) NOT NULL,
    max_days_per_year INT          NOT NULL,
    requires_document BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_leave_types_max_days CHECK (max_days_per_year > 0)
);

-- -----------------------------------------------------------------------------
-- 9. leave_requests
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leave_requests (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id      UUID          NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    leave_type_id    UUID          NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT,
    start_date       DATE          NOT NULL,
    end_date         DATE          NOT NULL,
    total_days       NUMERIC(5, 2) NOT NULL,
    reason           TEXT          NOT NULL,
    attachment_url   TEXT,
    status           VARCHAR(20)   NOT NULL DEFAULT 'PENDING',
    approver_id      UUID          REFERENCES users(id) ON DELETE SET NULL,
    approver_comment TEXT,
    decided_at       TIMESTAMPTZ,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_leave_requests_dates      CHECK (end_date >= start_date),
    CONSTRAINT chk_leave_requests_total_days CHECK (total_days > 0),
    CONSTRAINT chk_leave_requests_status     CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED'))
);

CREATE INDEX IF NOT EXISTS idx_leave_requests_employee_id   ON leave_requests (employee_id);
CREATE INDEX IF NOT EXISTS idx_leave_requests_leave_type_id ON leave_requests (leave_type_id);
CREATE INDEX IF NOT EXISTS idx_leave_requests_status        ON leave_requests (status);
CREATE INDEX IF NOT EXISTS idx_leave_requests_approver_id   ON leave_requests (approver_id);
CREATE INDEX IF NOT EXISTS idx_leave_requests_date_range    ON leave_requests (start_date, end_date);

DROP TRIGGER IF EXISTS trg_leave_requests_updated_at ON leave_requests;
CREATE TRIGGER trg_leave_requests_updated_at
    BEFORE UPDATE ON leave_requests
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 10. meeting_rooms
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS meeting_rooms (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code        VARCHAR(50)  NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    location    VARCHAR(255),
    capacity    INT          NOT NULL,
    equipment   JSONB        NOT NULL DEFAULT '[]'::jsonb,
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_meeting_rooms_capacity CHECK (capacity > 0)
);

CREATE INDEX IF NOT EXISTS idx_meeting_rooms_is_active ON meeting_rooms (is_active);

-- -----------------------------------------------------------------------------
-- 11. room_bookings (with btree_gist overlap exclusion constraint)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS room_bookings (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id     UUID         NOT NULL REFERENCES meeting_rooms(id) ON DELETE RESTRICT,
    booked_by   UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       VARCHAR(255) NOT NULL,
    description TEXT,
    start_time  TIMESTAMPTZ  NOT NULL,
    end_time    TIMESTAMPTZ  NOT NULL,
    status      VARCHAR(20)  NOT NULL DEFAULT 'CONFIRMED',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_room_bookings_time_order CHECK (end_time > start_time),
    CONSTRAINT chk_room_bookings_status     CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    CONSTRAINT excl_room_bookings_no_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(start_time, end_time, '[)') WITH &&
        )
        WHERE (status = 'CONFIRMED')
);

CREATE INDEX IF NOT EXISTS idx_room_bookings_room_id    ON room_bookings (room_id);
CREATE INDEX IF NOT EXISTS idx_room_bookings_booked_by  ON room_bookings (booked_by);
CREATE INDEX IF NOT EXISTS idx_room_bookings_time_range ON room_bookings (start_time, end_time);
CREATE INDEX IF NOT EXISTS idx_room_bookings_status     ON room_bookings (status);

DROP TRIGGER IF EXISTS trg_room_bookings_updated_at ON room_bookings;
CREATE TRIGGER trg_room_bookings_updated_at
    BEFORE UPDATE ON room_bookings
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

-- -----------------------------------------------------------------------------
-- 12. audit_logs (append-only activity log; never store passwords/hashes/tokens)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id    UUID         REFERENCES users(id) ON DELETE SET NULL,
    action      VARCHAR(100) NOT NULL,
    entity_type VARCHAR(100) NOT NULL,
    entity_id   UUID,
    old_values  JSONB,
    new_values  JSONB,
    ip_address  VARCHAR(64),
    user_agent  TEXT,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_id    ON audit_logs (actor_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action      ON audit_logs (action);
CREATE INDEX IF NOT EXISTS idx_audit_logs_entity_type ON audit_logs (entity_type);
CREATE INDEX IF NOT EXISTS idx_audit_logs_entity_id   ON audit_logs (entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at  ON audit_logs (created_at DESC);
