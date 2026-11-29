# E-Office System

ระบบสำนักงานอิเล็กทรอนิกส์ (FastAPI + Supabase-compatible PostgreSQL + React 18 + Docker Compose)
เอกสารสถาปัตยกรรมและ ERD ฉบับเต็มอยู่ที่ `docs/ARCHITECTURE.md`

## Phase 1 Scope (Completed)

- **Database & Migration (`supabase/`)**: ครบทั้ง 11 ตาราง, `btree_gist` exclusion constraint ป้องกันจองห้องประชุมชนกัน, trigger อัปเดต `updated_at`, ฟังก์ชัน `next_document_number(doc_type, year)` แบบ atomic และข้อมูล seed เริ่มต้น
- **Backend (`backend/`)**: FastAPI + SQLAlchemy 2.0 + Pydantic v2 + `bcrypt` + `PyJWT` พร้อม Auth (`/register`, `/login`, `/refresh` rotation, `/logout`, `/me`), Users & RBAC (`ADMIN` / `MANAGER` / `STAFF`), Departments และ Audit Logs
- **Frontend (`frontend/`)**: React 18 + TypeScript + Vite พร้อม Login/Register, Protected Routes, Dashboard แสดงสิทธิ์และเมนู 4 โมดูล + Audit Log สำหรับ Admin

---

## บัญชีทดสอบ (Demo Accounts)

สร้างอัตโนมัติด้วยสคริปต์ `python -m app.db_seed` (ใช้ bcrypt hash จริง):

| Role | Email | Password | Department |
| --- | --- | --- | --- |
| `ADMIN` | `admin@eoffice.local` | `Admin1234!` | `IT` |
| `MANAGER` | `manager@eoffice.local` | `Manager1234!` | `ENG` |
| `STAFF` | `staff@eoffice.local` | `Staff1234!` | `ENG` (Manager: `manager@eoffice.local`) |

---

## วิธีรันด้วย Docker Compose (แนะนำ)

1. คัดลอกไฟล์ตั้งค่า environment (ไม่บังคับ หากไม่สร้างจะใช้ค่า default สำหรับ development):
   ```bash
   cp .env.example .env
   ```
2. สั่ง build และรันทั้ง 3 services (`db`, `backend`, `frontend`):
   ```bash
   docker compose up --build
   ```
3. เปิดใช้งาน:
   - **Frontend (Nginx):** `http://localhost:8080`
   - **Backend Swagger UI:** `http://localhost:8000/docs`
   - **Health Check:** `http://localhost:8000/api/v1/health`

หากต้องการล้างฐานข้อมูลแล้วสร้างใหม่ตั้งแต่ต้น:
```bash
docker compose down -v
docker compose up --build
```

---

## วิธีรันแบบ Local Development (ไม่รัน Backend/Frontend ใน Docker)

### 1. รันฐานข้อมูล PostgreSQL (หรือเชื่อมต่อ Supabase Cloud)
```bash
docker compose up -d db
```
*(หรือตั้งค่า `DATABASE_URL` ใน `.env` ชี้ไปยัง PostgreSQL ของ Supabase Cloud แล้วรันไฟล์ `supabase/migrations/001_initial_schema.sql` และ `supabase/seed.sql`)*

### 2. รัน FastAPI Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python -m app.db_seed
uvicorn app.main:app --reload --port 8000
```

### 3. รัน React Frontend
```bash
cd frontend
npm install
npm run dev
```
เปิดเบราว์เซอร์ที่ `http://localhost:5173` (Vite proxy จะส่งต่อ `/api/*` ไปที่ `http://localhost:8000` อัตโนมัติ)

---

## การรันทดสอบ (สำหรับ QA)

โมเดล SQLAlchemy รองรับทั้ง PostgreSQL และ SQLite (`Uuid` และ `JSONB().with_variant(JSON, "sqlite")`) จึงสามารถรัน `pytest` ได้ทั้งแบบ SQLite in-memory และ PostgreSQL:

```bash
cd backend
pytest
```

## Phase 1 API Endpoints (`/api/v1`)

- `GET /api/v1/health` — ตรวจสอบสถานะ API และการเชื่อมต่อฐานข้อมูล
- `POST /api/v1/auth/register` — สมัครสมาชิก (บังคับ `role="STAFF"`, อีเมล lowercase)
- `POST /api/v1/auth/login` — เข้าสู่ระบบ รับ `access_token` + `refresh_token`
- `POST /api/v1/auth/refresh` — หมุนเวียน `refresh_token` และยกเลิก token เก่า
- `POST /api/v1/auth/logout` — ยกเลิก `refresh_token` และบันทึก Audit Log
- `GET /api/v1/auth/me` — ดึงข้อมูลผู้ใช้ปัจจุบัน
- `GET /api/v1/users`, `POST /api/v1/users`, `GET /api/v1/users/{user_id}`, `PATCH /api/v1/users/{user_id}` — จัดการผู้ใช้ตาม RBAC
- `GET /api/v1/departments`, `POST /api/v1/departments` — จัดการแผนก
- `GET /api/v1/audit-logs` — ดูประวัติการทำงาน (`ADMIN` เท่านั้น, รองรับ filter + pagination)
