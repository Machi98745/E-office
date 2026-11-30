# UniOffice — ระบบสำนักงานอิเล็กทรอนิกส์สำหรับมหาวิทยาลัย (Thai University e-Office)

ระบบสารบรรณอิเล็กทรอนิกส์ ใบลาออนไลน์ และจองห้องประชุม/ห้องสัมมนาสำหรับสถาบันอุดมศึกษาไทย (FastAPI + Supabase-compatible PostgreSQL 16 + React 18 TypeScript + Docker Compose)
เอกสารสถาปัตยกรรมและ ERD ฉบับเต็ม (12 ตาราง) อยู่ที่ `docs/ARCHITECTURE.md`

## ฟีเจอร์หลักที่พร้อมใช้งานจริง 100% (PostgreSQL 16 จริงทุกโมดูล)

1. **ระบบบุคลากร คณะ/สำนัก และแบ่งสิทธิ์ (Users, Faculties & RBAC — `ADMIN` / `MANAGER` / `STAFF`)**
   - สมัครสมาชิก (บังคับสิทธิ์ `STAFF`), เข้าสู่ระบบด้วย JWT + Refresh Token Rotation, ออกจากระบบพร้อม revoke token
   - รองรับตำแหน่งบริหาร/วิชาการ (`job_title`) และโครงสร้างหน่วยงานมหาวิทยาลัย 6 หน่วยงาน (`PRES`, `FENG`, `FSCI`, `REG`, `FIN`, `OIT`)
   - Admin สร้าง/แก้ไขบุคลากรและคณะ/หน่วยงาน, ป้องกัน Admin ลดสิทธิ์หรือปิดบัญชีตัวเอง
2. **ระบบสารบรรณอิเล็กทรอนิกส์มหาวิทยาลัย (University Saraban & Multi-step Endorsement)**
   - ออกเลขรับ-ส่งปี พ.ศ. อัตโนมัติแบบ atomic (`รับ-2569-0001`, `ส่ง-2569-0001`, `ภายใน-2569-0001`) ผ่านฟังก์ชัน PostgreSQL `next_document_number()` และเลขที่หนังสือราชการ (`อว 6601.xx/xxxx`)
   - รองรับชั้นความเร็ว 4 ระดับ (`ปกติ`, `ด่วน`, `ด่วนมาก`, `ด่วนที่สุด`) และชั้นความลับ 3 ระดับ (`ปกติ`, `ลับ`, `ลับมาก`)
   - แนบไฟล์ PDF/รูปภาพจริง (`POST /api/v1/files/upload` ตรวจ magic bytes สูงสุด 10 MB) และเปิดอ่าน PDF/รูปภาพในหน้าเว็บได้ทันที (Inline File Viewer)
   - เสนอเกษียณหนังสือและลงนามตามลำดับขั้น (`document_endorsements`): หัวหน้าภาควิชา → คณบดี พร้อมปุ่ม **เสนอเพื่อโปรดพิจารณา** (`ENDORSED`), **อนุมัติ / ลงนาม** (`APPROVED` → ปิดเรื่อง `COMPLETED`), **ส่งกลับแก้ไข** (`RETURNED` → `DRAFT`), และ **ไม่อนุมัติ** (`REJECTED`) บังคับลำดับขั้นไม่ให้ข้ามลำดับ (`409 Conflict`)
3. **ระบบยื่นใบลาและอนุมัติออนไลน์ (University Leave Requests)**
   - รองรับประเภทการลาตามระเบียบมหาวิทยาลัยไทย 4 ประเภท: ลาป่วย (`SICK`, 60 วัน, แนบใบรับรองแพทย์), ลากิจส่วนตัว (`PERSONAL`, 45 วัน), ลาพักผ่อนประจำปี (`ANNUAL`, 10 วัน), ลาไปราชการ / ฝึกอบรม / สัมมนา (`OFFICIAL`, 30 วัน, แนบหนังสือเชิญ/อนุมัติ)
   - คำนวณวันลาคงเหลือต่อประเภท, ตรวจวันลาซ้อน (`409 Conflict`), แนบไฟล์ PDF/รูปภาพและเปิดดูแนบได้จากตารางใบลา
   - ผู้บังคับบัญชา (หัวหน้าภาค/คณบดี) หรือ Admin กดอนุมัติ/ปฏิเสธพร้อมความเห็น (ป้องกันอนุมัติใบลาตัวเองและจำกัดขอบเขตคณะ/ทีม)
4. **ระบบจองห้องประชุมและห้องสัมมนา (University Room Bookings)**
   - ห้องประชุมตัวอย่าง 3 ห้อง (`ENG-301`, `SCI-202`, `PRES-501`) พร้อมรายการโสตทัศนูปกรณ์ (Admin เพิ่ม/แก้ไขห้องได้)
   - ป้องกันจองเวลาซ้อนทับ 2 ชั้น: Application check + PostgreSQL `btree_gist` Exclusion Constraint (`409 Conflict`)
5. **Audit Log & Modern SaaS Dashboard (`UniOffice`)**
   - บันทึกกิจกรรมสำคัญทั้งหมด (`AUTH_*`, `USER_*`, `DEPARTMENT_*`, `FILE_UPLOADED`, `DOC_*`, `LEAVE_*`, `ROOM_*`, `BOOKING_*`) พร้อมกรองรหัสผ่าน/โทเค็นออกอัตโนมัติ
   - Dashboard แสดง KPI แบบเรียลไทม์รวมรายการ **รอเกษียณ / ลงนาม** (`pending_endorsements_count`), Sidebar พับเก็บได้, Responsive Mobile Drawer, `IBM Plex Sans Thai`, Lucide Icons, Modal/Drawer Forms และ Inline PDF Viewer

---

## ลิงก์เข้าใช้งาน

| บริการ | URL |
| --- | --- |
| **หน้าเว็บหลัก (Frontend via Nginx)** | `http://localhost:3080` *(ปรับได้ผ่าน `FRONTEND_PORT` ใน `.env`)* |
| **เอกสาร API (Swagger UI)** | `http://localhost:8000/docs` *(ปรับได้ผ่าน `BACKEND_PORT` ใน `.env`)* |
| **Health Check (API + DB)** | `http://localhost:8000/api/v1/health` หรือ `http://localhost:3080/api/v1/health` |

---

## บัญชีทดสอบ (Demo Accounts — มหาวิทยาลัย)

สร้างอัตโนมัติแบบ idempotent ผ่าน `python -m app.db_seed` (รันอัตโนมัติเมื่อสตาร์ต Docker Compose) พร้อมไฟล์ PDF ตัวอย่าง 3 ไฟล์ และข้อมูลพรีเซนต์ครบทุกโมดูล (หนังสือราชการ พ.ศ. 3 ฉบับรวมบันทึกข้อความที่รอคณบดีลงนามต่อจากหัวหน้าภาค, ใบลา 3 รายการพร้อมไฟล์แนบ, การจองห้องประชุม 2 รายการ, และ Audit Logs):

| สิทธิ์ (Role) | ชื่อ-สกุล / ตำแหน่ง | อีเมล (Email) | รหัสผ่าน (Password) | สังกัด |
| --- | --- | --- | --- | --- |
| **`ADMIN`** | นายธนากร วัฒนากูล (ผู้ดูแลระบบสารสนเทศ) | `admin@eoffice.local` | `Admin1234!` | `OIT` สำนักวิทยบริการและเทคโนโลยีสารสนเทศ |
| **`MANAGER`** | ผศ.ดร.สมชาย ใจดี (หัวหน้าภาควิชาวิศวกรรมคอมพิวเตอร์) | `manager@eoffice.local` | `Manager1234!` | `FENG` คณะวิศวกรรมศาสตร์ |
| **`MANAGER`** | รศ.ดร.วิภาดา สุขเจริญ (คณบดีคณะวิศวกรรมศาสตร์) | `dean@eoffice.local` | `Dean1234!` | `FENG` คณะวิศวกรรมศาสตร์ |
| **`STAFF`** | อ.กิตติพงษ์ รัตนโชติ (อาจารย์ประจำภาควิชาวิศวกรรมคอมพิวเตอร์) | `staff@eoffice.local` | `Staff1234!` | `FENG` คณะวิศวกรรมศาสตร์ |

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

หากต้องการล้างฐานข้อมูลและสร้างข้อมูลตั้งต้นมหาวิทยาลัยใหม่ตั้งแต่ต้น:
```bash
docker compose down -v
docker compose up -d --build
```

---

## วิธีรันแบบ Local Development (แยก Backend / Frontend)

### 1. รันฐานข้อมูล PostgreSQL (หรือใช้ Supabase Cloud)
```bash
docker compose up -d db
```
*(สำหรับ Supabase Cloud: ตั้งค่า `DATABASE_URL` ใน `.env` ชี้ไปยัง PostgreSQL URI ของ Supabase แล้วรันไฟล์ `supabase/migrations/001_initial_schema.sql`, `supabase/migrations/002_university_eoffice.sql` และ `supabase/seed.sql`)*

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
| **Files (Attachments)** | `POST /files/upload` (PDF/PNG/JPG ≤ 10 MB), `GET /files/{stored_name}` |
| **Documents & Endorsements** | `GET/POST /documents`, `GET/PATCH /documents/{doc_id}`, `POST /documents/{doc_id}/send`, `POST /documents/{doc_id}/recipients/action`, `POST /documents/{doc_id}/endorsements/{step_id}/action`, `POST /documents/{doc_id}/status` |
| **Leave Requests** | `GET /leaves/types`, `GET /leaves/balances`, `GET/POST /leaves`, `POST /leaves/{leave_id}/decision`, `POST /leaves/{leave_id}/cancel` |
| **Meeting Rooms & Bookings** | `GET/POST /rooms`, `PATCH /rooms/{room_id}`, `GET/POST /bookings`, `POST /bookings/{booking_id}/cancel` |
| **Audit Logs** | `GET /audit-logs` (`ADMIN` เท่านั้น, รองรับ `action`, `entity_type`, `actor_id`, `limit`, `offset`) |

---

## การรันชุดทดสอบอัตโนมัติ (Pytest)

```bash
cd backend
pytest -v
```
