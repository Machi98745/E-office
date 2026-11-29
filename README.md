# E-Office System

ระบบสำนักงานอิเล็กทรอนิกส์ (FastAPI + Supabase-compatible PostgreSQL 16 + React 18 TypeScript + Docker Compose)
เอกสารสถาปัตยกรรมและ ERD ฉบับเต็มอยู่ที่ `docs/ARCHITECTURE.md`

## ฟีเจอร์หลักที่พร้อมใช้งานจริง 100% (Database จริงทุกโมดูล)

1. **ระบบผู้ใช้และแบ่งสิทธิ์ (Users & RBAC — `ADMIN` / `MANAGER` / `STAFF`)**
   - สมัครสมาชิก (บังคับสิทธิ์ `STAFF`), เข้าสู่ระบบด้วย JWT + Refresh Token Rotation, ออกจากระบบพร้อม revoke token
   - Admin สร้าง/แก้ไขผู้ใช้, ป้องกัน Admin ลดสิทธิ์หรือปิดบัญชีตัวเอง, จัดการแผนก (`IT`, `ENG`, `HR`, `FIN`)
2. **ระบบรับ-ส่งเอกสารพร้อมออกเลขที่อัตโนมัติ (Documents)**
   - ออกเลขที่อัตโนมัติแบบ atomic (`IN-YYYY-NNNN`, `OUT-YYYY-NNNN`, `INT-YYYY-NNNN`) ผ่านฟังก์ชัน PostgreSQL `next_document_number()`
   - กำหนดผู้รับจากรายชื่อผู้ใช้, ส่งเอกสาร, กดรับทราบ (`READ` / `ACKNOWLEDGED`) หรือส่งต่อ (`FORWARDED`) พร้อมหมายเหตุ
3. **ระบบยื่นใบลาและอนุมัติออนไลน์ (Leave Requests)**
   - คำนวณวันลาคงเหลือต่อประเภท (`ANNUAL`, `SICK`, `PERSONAL`), ตรวจวันลาซ้อน (`409 Conflict`), ตรวจโควตาวันลา
   - Manager / Admin กดอนุมัติหรือปฏิเสธพร้อมความเห็น (ป้องกัน Manager อนุมัติใบลาตัวเองและจำกัดขอบเขตเฉพาะทีม/แผนก), เจ้าของใบลายกเลิกใบลาที่ยัง `PENDING` ได้
4. **ระบบจองห้องประชุมแบบเช็กเวลาชนกัน (Meeting Room Bookings)**
   - แสดงห้องประชุมพร้อมอุปกรณ์ (Admin เพิ่มห้องได้)
   - ป้องกันจองเวลาซ้อนทับ 2 ชั้น: Application check + PostgreSQL `btree_gist` Exclusion Constraint (`409 Conflict`)
5. **Audit Log & Modern SaaS Dashboard**
   - บันทึกกิจกรรมสำคัญทั้งหมด (`AUTH_*`, `USER_*`, `DEPARTMENT_*`, `DOC_*`, `LEAVE_*`, `ROOM_*`, `BOOKING_*`) พร้อมชื่อผู้ทำรายการและกรองรหัสผ่าน/โทเค็นออกอัตโนมัติ
   - หน้าเว็บสไตล์ Modern SaaS Dashboard (Sidebar พับเก็บได้, Responsive Mobile Drawer, `IBM Plex Sans Thai`, Lucide Icons, KPI Cards, Search/Filter, Modal/Drawer Forms, Skeleton, Empty States, Toast Notifications) พร้อม URL Routing จริง (กด F5 ข้อมูลไม่หาย)

---

## ลิงก์เข้าใช้งาน

| บริการ | URL |
| --- | --- |
| **หน้าเว็บหลัก (Frontend via Nginx)** | `http://localhost:3080` *(ปรับได้ผ่าน `FRONTEND_PORT` ใน `.env`)* |
| **เอกสาร API (Swagger UI)** | `http://localhost:8000/docs` *(ปรับได้ผ่าน `BACKEND_PORT` ใน `.env`)* |
| **Health Check (API + DB)** | `http://localhost:8000/api/v1/health` หรือ `http://localhost:3080/api/v1/health` |

---

## บัญชีทดสอบ (Demo Accounts)

สร้างอัตโนมัติแบบ idempotent ผ่าน `python -m app.db_seed` (รันอัตโนมัติเมื่อสตาร์ต Docker Compose) พร้อมข้อมูลตัวอย่างสำหรับพรีเซนต์ทันที (เอกสาร 3 ฉบับ, ใบลา 2 ใบ — อนุมัติแล้ว 1 และรออนุมัติ 1, การจองห้องประชุม 2 รายการ, และ Audit Logs):

| สิทธิ์ (Role) | อีเมล (Email) | รหัสผ่าน (Password) | แผนก | สิทธิ์การใช้งานหลัก |
| --- | --- | --- | --- | --- |
| **`ADMIN`** | `admin@eoffice.local` | `Admin1234!` | `IT` | จัดการผู้ใช้/แผนก/ห้องประชุม, อนุมัติใบลาทั้งหมด, ดู Audit Log |
| **`MANAGER`** | `manager@eoffice.local` | `Manager1234!` | `ENG` | ดูสมาชิกในแผนก, อนุมัติ/ปฏิเสธใบลาของทีม (`ENG`), จัดการเอกสารและห้องประชุม |
| **`STAFF`** | `staff@eoffice.local` | `Staff1234!` | `ENG` | สร้าง/รับทราบเอกสาร, ยื่นและยกเลิกใบลาของตัวเอง, จองห้องประชุม |

---

## วิธีรันระบบด้วย Docker Compose (แนะนำ)

1. คัดลอกไฟล์ตั้งค่า environment (ไม่บังคับ หากไม่สร้างจะใช้ค่าเริ่มต้นสำหรับการพัฒนา):
   ```bash
   cp .env.example .env
   ```
2. สั่ง build และรันทั้ง 3 บริการ (`db`, `backend`, `frontend`):
   ```bash
   docker compose up --build
   ```
   *(หรือรันแบบ background: `docker compose up -d --build`)*
3. เปิดเบราว์เซอร์ไปที่ `http://localhost:3080` แล้วเข้าสู่ระบบด้วยบัญชีทดสอบด้านบน

หากต้องการล้างฐานข้อมูลและสร้างข้อมูลตั้งต้นใหม่ตั้งแต่ต้น:
```bash
docker compose down -v
docker compose up --build
```

---

## วิธีรันแบบ Local Development (แยก Backend / Frontend)

### 1. รันฐานข้อมูล PostgreSQL (หรือใช้ Supabase Cloud)
```bash
docker compose up -d db
```
*(สำหรับ Supabase Cloud: ตั้งค่า `DATABASE_URL` ใน `.env` ชี้ไปยัง PostgreSQL URI ของ Supabase แล้วรันไฟล์ `supabase/migrations/001_initial_schema.sql` และ `supabase/seed.sql`)*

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
เปิดเบราว์เซอร์ที่ `http://localhost:5173` (Vite dev proxy ส่งต่อ `/api/*` ไปยัง `http://localhost:8000` อัตโนมัติ)

---

## สรุป API Endpoints ทั้งหมด (`/api/v1`)

| หมวดหมู่ | Endpoints |
| --- | --- |
| **Health & Dashboard** | `GET /health`, `GET /dashboard/summary` |
| **Auth** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` |
| **Users & Departments** | `GET /users/directory`, `GET/POST /users`, `GET/PATCH /users/{user_id}`, `GET/POST /departments` |
| **Documents** | `GET/POST /documents`, `GET/PATCH /documents/{doc_id}`, `POST /documents/{doc_id}/send`, `POST /documents/{doc_id}/recipients/action`, `POST /documents/{doc_id}/status` |
| **Leave Requests** | `GET /leaves/types`, `GET /leaves/balances`, `GET/POST /leaves`, `POST /leaves/{leave_id}/decision`, `POST /leaves/{leave_id}/cancel` |
| **Meeting Rooms & Bookings** | `GET/POST /rooms`, `PATCH /rooms/{room_id}`, `GET/POST /bookings`, `POST /bookings/{booking_id}/cancel` |
| **Audit Logs** | `GET /audit-logs` (`ADMIN` เท่านั้น, รองรับ `action`, `entity_type`, `actor_id`, `limit`, `offset`) |

---

## การรันชุดทดสอบอัตโนมัติ (Pytest)

```bash
cd backend
pytest -v
```
