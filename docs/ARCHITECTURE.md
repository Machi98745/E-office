# E-Office System — Architecture, ERD & Phase Plan

> Maintained by `Manager` (Tech Lead) as the single source of truth for `Developer`, `QA`, and `DevOps`.
> Project Root: `C:\Users\stomk\OpenBot\Shared\e-office-system`

---

## 1. Tech Stack & Deployment Strategy

- **Backend:** Python 3.12+ (FastAPI, Pydantic v2, SQLAlchemy 2.0, `psycopg[binary]`, `PyJWT`, `bcrypt`)
- **Database:** PostgreSQL 16 (Supabase-compatible schema with `gen_random_uuid()`, `btree_gist` exclusion constraint, and RLS-ready structure). Runs locally via Docker Compose (`postgres:16-alpine`) and connects to Supabase Cloud PostgreSQL by changing `DATABASE_URL` and optional `SUPABASE_URL`/`SUPABASE_ANON_KEY` in `.env`.
- **Frontend:** React 18 + TypeScript + Vite (served via Nginx in Docker Compose with `/api` reverse proxy to `backend:8000`)
- **Containerization:** Docker Compose (`db`, `backend`, `frontend`)
- **Testing:** `pytest`, `httpx` / `fastapi.testclient` (Backend unit & integration tests)

---

## 2. Database Schema (ERD)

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
    users ||--o{ leave_requests : "requests"
    users ||--o{ leave_requests : "approves"
    leave_types ||--o{ leave_requests : "categorizes"
    meeting_rooms ||--o{ room_bookings : "booked_in"
    users ||--o{ room_bookings : "books"
    users ||--o{ audit_logs : "performs"

    departments {
        uuid id PK
        varchar code UK
        varchar name
        timestamptz created_at
    }

    users {
        uuid id PK
        varchar email UK
        text password_hash
        varchar full_name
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
        int year
        int last_number
    }

    documents {
        uuid id PK
        varchar doc_number UK "e.g. IN-2026-0001"
        varchar doc_type "INCOMING|OUTGOING|INTERNAL"
        varchar title
        text description
        varchar priority "NORMAL|URGENT|CRITICAL"
        varchar status "DRAFT|SENT|RECEIVED|COMPLETED|ARCHIVED"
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

    leave_types {
        uuid id PK
        varchar code UK "ANNUAL|SICK|PERSONAL"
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
        varchar code UK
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
1. **Roles (`users.role`):** Strictly constrained to `ADMIN`, `MANAGER`, `STAFF`. Public registration ALWAYS creates `STAFF` (never trusts client-provided `role`).
2. **Document Auto-Numbering (`document_sequences`):** Composite unique `(doc_type, year)` updated atomically via `INSERT ... ON CONFLICT (doc_type, year) DO UPDATE SET last_number = document_sequences.last_number + 1 RETURNING last_number` inside a DB transaction. Prefix format: `IN-YYYY-NNNN`, `OUT-YYYY-NNNN`, `INT-YYYY-NNNN`.
3. **Leave Date Validation:** `CHECK (end_date >= start_date)` and `CHECK (total_days > 0)`.
4. **Meeting Room Overlap Prevention:**
   - Enable PostgreSQL extension `btree_gist`.
   - Table constraint: `EXCLUDE USING gist (room_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&) WHERE (status = 'CONFIRMED')`.
   - Prevents double-booking race conditions at database level, paired with application-level `409 Conflict` check.
5. **Audit Trail (`audit_logs`):** Append-only log recording actor, action, entity type/id, sanitized `old_values`/`new_values` (NEVER storing passwords, hashes, or raw tokens), IP address, and user agent.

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
│   │   └── 001_initial_schema.sql
│   └── seed.sql
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── security.py
│   │   │   └── deps.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── department.py
│   │   │   ├── user.py
│   │   │   ├── refresh_token.py
│   │   │   ├── document.py
│   │   │   ├── leave.py
│   │   │   ├── booking.py
│   │   │   └── audit_log.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── common.py
│   │   │   ├── auth.py
│   │   │   ├── user.py
│   │   │   └── audit_log.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py
│   │   │   ├── user_service.py
│   │   │   └── audit_service.py
│   │   └── api/
│   │       ├── __init__.py
│   │       └── v1/
│   │           ├── __init__.py
│   │           ├── router.py
│   │           ├── health.py
│   │           ├── auth.py
│   │           ├── users.py
│   │           └── audit_logs.py
│   └── tests/
│       └── ... (owned by QA)
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── api/
        │   └── client.ts
        ├── context/
        │   └── AuthContext.tsx
        ├── components/
        │   ├── ProtectedRoute.tsx
        │   └── Layout.tsx
        ├── pages/
        │   ├── LoginPage.tsx
        │   └── DashboardPage.tsx
        └── styles/
            └── global.css
```

---

## 4. Phase Plan

| Phase | Scope | Deliverables |
| --- | --- | --- |
| **Phase 1 (Current)** | **Foundation, Database, Auth/RBAC & Audit Log** | Complete SQL migration (all 11 tables) & seed data, Docker Compose (`db`, `backend`, `frontend`), FastAPI Auth (`register`, `login`, `refresh`, `logout`, `me`), User & Role management (`ADMIN`/`MANAGER`/`STAFF`), Audit Log service & viewer API, React Auth + Dashboard shell, QA review & pytest suite |
| **Phase 2** | **Document Management & Auto-Numbering** | Atomic `IN/OUT/INT-YYYY-NNNN` numbering, document CRUD, recipient routing & acknowledge/forward status, file upload (Supabase Storage / local), Audit Log hooks, React Document UI + QA tests |
| **Phase 3** | **Online Leave Request & Approval** | Leave balance calculation by `leave_types`, date-overlap validation, submit/approve/reject/cancel workflow for Manager/Admin, Audit Log hooks, React Leave UI + QA tests |
| **Phase 4** | **Meeting Room Booking, Dashboard & Polish** | Room CRUD (Admin), booking API with conflict detection (App + DB `EXCLUDE USING gist`), Calendar/Schedule UI, Dashboard KPI summary, Audit Log UI, Supabase Cloud deploy guide & E2E QA |

---

## 5. Phase 1 API & Security Contract

### Environment Variables (`.env.example`)
- `APP_ENV=development`
- `DATABASE_URL=postgresql+psycopg://eoffice:eoffice_dev_pass@localhost:5432/eoffice` (in Docker: `@db:5432/eoffice`)
- `JWT_SECRET_KEY=change-me-to-a-long-random-secret-key-min-32-chars`
- `JWT_ALGORITHM=HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES=30`
- `REFRESH_TOKEN_EXPIRE_DAYS=7`
- `CORS_ORIGINS=http://localhost:5173,http://localhost:8080`
- `SUPABASE_URL=` (optional, for Supabase Cloud mode)
- `SUPABASE_ANON_KEY=` (optional)
- `SUPABASE_SERVICE_ROLE_KEY=` (optional)

### Phase 1 Endpoints (`/api/v1`)
1. **Health**
   - `GET /api/v1/health` — Public. Verifies DB connectivity (`SELECT 1`). Returns `200 {"status": "ok", "database": "connected"}` (or `503` if DB unreachable).
2. **Auth (`/api/v1/auth`)**
   - `POST /api/v1/auth/register` — Public. Registers a new user. Always assigns `role="STAFF"` (ignore/reject any client-supplied role). Email normalized to lowercase. Duplicate email → `409`. Password min 8 chars, hashed with `bcrypt`. Logs `AUTH_REGISTER` in `audit_logs`. Returns `201` with `{user, access_token, refresh_token, token_type}`.
   - `POST /api/v1/auth/login` — Public. Verifies email/password and `is_active=True`. Invalid credentials → `401`, inactive user → `403`. Logs `AUTH_LOGIN` (and optionally `AUTH_LOGIN_FAILED` with no password stored). Returns `200` with `{user, access_token, refresh_token, token_type}`.
   - `POST /api/v1/auth/refresh` — Public (takes `refresh_token`). Validates hash in `refresh_tokens`, checks not expired & not revoked, rotates refresh token (revokes old, issues new). Invalid/revoked/expired → `401`.
   - `POST /api/v1/auth/logout` — Authenticated (or accepts `refresh_token`). Revokes the refresh token in DB and logs `AUTH_LOGOUT`. Returns `200`.
   - `GET /api/v1/auth/me` — Authenticated. Returns current user profile (never exposes `password_hash`).
3. **Users & RBAC (`/api/v1/users`)**
   - `GET /api/v1/users` — `ADMIN` sees all users; `MANAGER` sees users in their own department (or managed by them); `STAFF` → `403`. Supports optional `?role=`, `?department_id=`, `?is_active=`.
   - `POST /api/v1/users` — `ADMIN` only (`403` otherwise). Creates user with specified `role` (`ADMIN`, `MANAGER`, `STAFF`), `department_id`, `manager_id`. Logs `USER_CREATED`.
   - `GET /api/v1/users/{user_id}` — `ADMIN`, `MANAGER` (own dept/subordinates), or self (`user_id == current_user.id`). Otherwise `403`. Invalid UUID → `422` or `400`, not found → `404`.
   - `PATCH /api/v1/users/{user_id}` — `ADMIN` only. Updates `full_name`, `role`, `department_id`, `manager_id`, `is_active`. Prevents an Admin from accidentally deactivating or demoting themselves (`400`). Logs `USER_UPDATED` with sanitized `old_values`/`new_values`.
4. **Departments (`/api/v1/departments`)**
   - `GET /api/v1/departments` — Authenticated. Lists all departments.
   - `POST /api/v1/departments` — `ADMIN` only. Creates a department. Logs `DEPARTMENT_CREATED`.
5. **Audit Logs (`/api/v1/audit-logs`)**
   - `GET /api/v1/audit-logs` — `ADMIN` only (`403` for `MANAGER`/`STAFF`). Supports filtering by `actor_id`, `action`, `entity_type`, `limit` (default 50, max 200), `offset`. Ordered by `created_at DESC`.

### Demo Seed Accounts (`supabase/seed.sql`)
- `admin@eoffice.local` / `Admin1234!` (`ADMIN`, Dept: `IT`)
- `manager@eoffice.local` / `Manager1234!` (`MANAGER`, Dept: `ENG`)
- `staff@eoffice.local` / `Staff1234!` (`STAFF`, Dept: `ENG`, manager: `manager@eoffice.local`)

### Security & Coding Standards
- Never return `password_hash` or raw tokens in any response or audit log.
- Use SQLAlchemy parameterized queries everywhere (zero raw string SQL interpolation).
- Use `bcrypt` directly (avoid `passlib` compatibility issues on Python 3.12+/3.14) and `PyJWT`.
- Keep database session handling clean and compatible with both PostgreSQL (Docker/Supabase) and SQLite in-memory/PostgreSQL test databases. Note: Since models use UUID & JSONB, use SQLAlchemy's `JSON` / `Uuid` or dialect-aware types (`JSONB().with_variant(JSON, "sqlite")` and `UUID(as_uuid=True)`) so unit tests can run cleanly against BOTH PostgreSQL and SQLite if needed!
- On FastAPI startup (or via a clean init script), support PostgreSQL migrations via `supabase/migrations/001_initial_schema.sql` and Docker Postgres `/docker-entrypoint-initdb.d/`.
