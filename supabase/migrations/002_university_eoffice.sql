-- =============================================================================
-- Migration: 002_university_eoffice.sql (Idempotent Upgrade)
-- Upgrades existing databases to Thai University e-Office (12 tables)
-- =============================================================================

-- 1. users.job_title
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS job_title VARCHAR(150);

-- 2. documents: official_book_no, confidentiality, expanded priority & status
ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS official_book_no VARCHAR(100);

ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS confidentiality VARCHAR(20) NOT NULL DEFAULT 'NORMAL';

ALTER TABLE documents
    ALTER COLUMN status TYPE VARCHAR(30);

ALTER TABLE documents DROP CONSTRAINT IF EXISTS chk_documents_priority;
ALTER TABLE documents
    ADD CONSTRAINT chk_documents_priority
        CHECK (priority IN ('NORMAL', 'URGENT', 'VERY_URGENT', 'CRITICAL'));

ALTER TABLE documents DROP CONSTRAINT IF EXISTS chk_documents_confidentiality;
ALTER TABLE documents
    ADD CONSTRAINT chk_documents_confidentiality
        CHECK (confidentiality IN ('NORMAL', 'CONFIDENTIAL', 'SECRET'));

ALTER TABLE documents DROP CONSTRAINT IF EXISTS chk_documents_status;
ALTER TABLE documents
    ADD CONSTRAINT chk_documents_status
        CHECK (status IN ('DRAFT', 'SENT', 'PENDING_APPROVAL', 'RECEIVED', 'COMPLETED', 'REJECTED', 'ARCHIVED'));

-- 3. Update next_document_number() to Thai Buddhist Era (พ.ศ.) format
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

-- 4. Table #12: document_endorsements (เกษียณหนังสือหลายลำดับขั้น)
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
