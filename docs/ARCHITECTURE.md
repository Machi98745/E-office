# UniOffice (Thai University e-Office System) — Architecture & ERD

> Single source of truth for `Developer`, `QA`, and `DevOps`.
> Project Root: `C:\Users\stomk\OpenBot\Shared\e-office-system`

---

## 1. Tech Stack & Deployment Strategy

- **Backend:** Python 3.12+ (FastAPI, Pydantic v2, SQLAlchemy 2.0, `psycopg[binary]`, `PyJWT`, `bcrypt`, `python-multipart`)
- **Database:** PostgreSQL 16 (Supabase-compatible schema with 12 tables, `gen_random_uuid()`, `btree_gist` exclusion constraint, and RLS-ready structure). Runs locally via Docker Compose (`postgres:16-alpine`) and connects to Supabase Cloud PostgreSQL by changing `DATABASE_URL` in `.env`.
- **File Storage:** Local persistent volume (`UPLOAD_DIR=/app/uploads` backed by Docker volume `uploads_data`), validating file extension + magic bytes (`PDF`, `PNG`, `JPEG`, max 10 MB), UUID stored filenames, served via authenticated `GET /api/v1/files/{stored_name}` with `X-Content-Type-Options: nosniff`.
- **Frontend:** React 18 + TypeScript + Vite (served via Nginx in Docker Compose with `client_max_body_size 12m;` and `/api` reverse proxy to `backend:8000`)
- **Containerization:** Docker Compose (`db`, `backend`, `frontend`)
- **Testing:** `pytest`, `httpx` / `fastapi.testclient` (Backend unit & integration tests)

---

## 2. Database Schema (ERD — 12 Tables)

```mermaid
erDiagram
    departments ||--o{ users : "has"
    users ||--o{ users : "manages"
    users ||--o{ refresh_tokens : "owns"
    users ||--o{ documents : "sends"
    departments ||--o{ documents : "from_dept"
    departments ||--o{ documents : "to_dept"
    documents ||--o{ document_recipients : "routed_to"
    users ||--o{ document_recipients : "receives"
    documents ||--o{ document_endorsements : "endorsed_in"
    users ||--o{ document_endorsements : "signs"
    users ||--o{ leave_requests : "requests"
    users ||--o{ leave_requests : "approves"
    leave_types ||--o{ leave_requests : "categorizes"
    meeting_rooms ||--o{ room_bookings : "booked_in"
    users ||--o{ room_bookings : "books"
    users ||--o{ audit_logs : "performs"

    departments {
        uuid id PK
        varchar code UK "PRES|FENG|FSCI|REG|FIN|OIT"
        varchar name
        timestamptz created_at
    }

    users {
        uuid id PK
        varchar email UK
        text password_hash
        varchar full_name
        varchar job_title
        varchar role "ADMIN|MANAGER|STAFF"
        uuid department_id FK
        uuid manager_id FK
        boolean is_active
        uuid supabase_uid UK
        timestamptz created_at
        timestamptz updated_at
    }

    refresh_tokens {
        uuid id PK
        uuid user_id FK
        varchar token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }

    document_sequences {
        serial id PK
        varchar doc_type "INCOMING|OUTGOING|INTERNAL"
        int year "Buddhist Era e.g. 2569"
        int last_number
    }

    documents {
        uuid id PK
        varchar doc_number UK "e.g. รับ-2569-0001"
        varchar official_book_no "e.g. อว 6601.02/0001"
        varchar doc_type "INCOMING|OUTGOING|INTERNAL"
        varchar title
        text description
        varchar priority "NORMAL|URGENT|VERY_URGENT|CRITICAL"
        varchar confidentiality "NORMAL|CONFIDENTIAL|SECRET"
        varchar status "DRAFT|SENT|PENDING_APPROVAL|RECEIVED|COMPLETED|REJECTED|ARCHIVED"
        text file_url
        uuid sender_id FK
        uuid from_department_id FK
        uuid to_department_id FK
        varchar external_org
        timestamptz created_at
        timestamptz updated_at
    }

    document_recipients {
        uuid id PK
        uuid document_id FK
        uuid recipient_user_id FK
        varchar status "PENDING|READ|ACKNOWLEDGED|FORWARDED"
        text note
        timestamptz action_at
        timestamptz created_at
    }

    document_endorsements {
        uuid id PK
        uuid document_id FK
        int step_order
        uuid signer_id FK
        varchar signer_title
        varchar action "PENDING|ENDORSED|APPROVED|REJECTED|RETURNED"
        text comment
        timestamptz acted_at
        timestamptz created_at
    }

    leave_types {
        uuid id PK
        varchar code UK "SICK|PERSONAL|ANNUAL|OFFICIAL"
        varchar name
        int max_days_per_year
        boolean requires_document
    }

    leave_requests {
        uuid id PK
        uuid employee_id FK
        uuid leave_type_id FK
        date start_date
        date end_date
        numeric total_days
        text reason
        text attachment_url
        varchar status "PENDING|APPROVED|REJECTED|CANCELLED"
        uuid approver_id FK
        text approver_comment
        timestamptz decided_at
        timestamptz created_at
        timestamptz updated_at
    }

    meeting_rooms {
        uuid id PK
        varchar code UK "ENG-301|SCI-202|PRES-501"
        varchar name
        varchar location
        int capacity
        jsonb equipment
        boolean is_active
        timestamptz created_at
    }

    room_bookings {
        uuid id PK
        uuid room_id FK
        uuid booked_by FK
        varchar title
        text description
        timestamptz start_time
        timestamptz end_time
        varchar status "CONFIRMED|CANCELLED"
        timestamptz created_at
        timestamptz updated_at
    }

    audit_logs {
        uuid id PK
        uuid actor_id FK
        varchar action
        varchar entity_type
        uuid entity_id
        jsonb old_values
        jsonb new_values
        varchar ip_address
        text user_agent
        timestamptz created_at
    }
```

### Key Database Constraints & Design Guarantees
1. **Roles (`users.role`):** Strictly constrained to `ADMIN`, `MANAGER`, `STAFF`. Public registration ALWAYS creates `STAFF`. Academic/administrative titles are stored in `users.job_title`.
2. **Buddhist Era Document Auto-Numbering (`document_sequences` & `next_document_number()`):** Composite unique `(doc_type, year)` converts AD years `< 2400` to Buddhist Era (`year + 543`) and increments atomically to generate `รับ-2569-0001`, `ส่ง-2569-0001`, `ภายใน-2569-0001`. Outgoing/internal documents auto-populate `official_book_no` (e.g. `อว 6601.02/0001`) if omitted.
3. **Multi-step Endorsement Workflow (`document_endorsements`):** Unique `(document_id, step_order)`. Enforces sequential signing (`409 Conflict` if earlier steps are still `PENDING` or step already acted) and signer RBAC (`signer_id == current_user.id` or `ADMIN`, else `403`). Transitions: `ENDORSED` → `PENDING_APPROVAL`, `APPROVED` → `COMPLETED`, `REJECTED` → `REJECTED`, `RETURNED` → `DRAFT`.
4. **Leave Date Validation:** `CHECK (end_date >= start_date)` and `CHECK (total_days > 0)`. Supports 4 Thai university leave types (`SICK` 60d, `PERSONAL` 45d, `ANNUAL` 10d, `OFFICIAL` 30d).
5. **Meeting Room Overlap Prevention:** PostgreSQL `btree_gist` exclusion constraint `EXCLUDE USING gist (room_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&) WHERE (status = 'CONFIRMED')`, paired with application-level `409 Conflict` check.
6. **File Attachment Security:** `POST /api/v1/files/upload` validates allowed extensions (`.pdf`, `.png`, `.jpg`, `.jpeg`), magic bytes (`%PDF-`, PNG signature, JPEG SOI), max 10 MB (`413`), and stores files under generated UUID names. `GET /api/v1/files/{stored_name}` validates strict regex to block path traversal and serves with `Content-Disposition: inline` and `X-Content-Type-Options: nosniff`.
7. **Audit Trail (`audit_logs`):** Append-only log recording sanitized `old_values`/`new_values` (never storing passwords, hashes, or raw tokens), IP address (truncated safely to 64 chars), and user agent.

---

## 3. Directory Structure

```text
e-office-system/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   └── ARCHITECTURE.md
├── supabase/
│   ├── migrations/
│   │   ├── 001_initial_schema.sql
│   │   └── 002_university_eoffice.sql
│   └── seed.sql
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py
│   │   ├── db_seed.py
│   │   ├── core/ (config.py, database.py, security.py, deps.py)
│   │   ├── models/ (department.py, user.py, refresh_token.py, document.py, leave.py, booking.py, audit_log.py)
│   │   ├── schemas/ (common.py, auth.py, user.py, document.py, leave.py, booking.py, dashboard.py, audit_log.py)
│   │   ├── services/ (auth_service.py, user_service.py, document_service.py, leave_service.py, booking_service.py, audit_service.py)
│   │   └── api/v1/ (router.py, health.py, auth.py, users.py, files.py, documents.py, leaves.py, bookings.py, dashboard.py, audit_logs.py)
│   └── tests/ (owned by QA)
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── index.html
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── context/AuthContext.tsx
        ├── components/ (Layout.tsx, ProtectedRoute.tsx, sections/*, ui/FilePreviewModal.tsx, ui/Modal.tsx, ui/StatusBadge.tsx, ...)
        ├── pages/ (LoginPage.tsx, DashboardPage.tsx, DocumentsPage.tsx, LeavesPage.tsx, RoomsPage.tsx, AdminUsersPage.tsx, AdminDepartmentsPage.tsx, AdminAuditLogsPage.tsx)
        └── styles/global.css
```

---

## 4. University Demo Seed Accounts (`backend/app/db_seed.py`)

| Role | Name & Title | Email | Password | Faculty / Office |
| --- | --- | --- | --- | --- |
| `ADMIN` | นายธนากร วัฒนากูล (ผู้ดูแลระบบสารสนเทศ) | `admin@eoffice.local` | `Admin1234!` | `OIT` |
| `MANAGER` | ผศ.ดร.สมชาย ใจดี (หัวหน้าภาควิชาวิศวกรรมคอมพิวเตอร์) | `manager@eoffice.local` | `Manager1234!` | `FENG` (manager: `dean`) |
| `MANAGER` | รศ.ดร.วิภาดา สุขเจริญ (คณบดีคณะวิศวกรรมศาสตร์) | `dean@eoffice.local` | `Dean1234!` | `FENG` |
| `STAFF` | อ.กิตติพงษ์ รัตนโชติ (อาจารย์ประจำภาควิชาวิศวกรรมคอมพิวเตอร์) | `staff@eoffice.local` | `Staff1234!` | `FENG` (manager: `manager`) |
