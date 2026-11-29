import { useEffect, useState } from "react";

import {
  apiClient,
  type AuditLogItem,
  type Department,
  type HealthResponse,
  type User,
} from "../api/client";
import { Layout, type SectionKey } from "../components/Layout";
import { useAuth } from "../context/AuthContext";

const MODULE_CARDS = [
  {
    key: "users" as SectionKey,
    title: "1. ผู้ใช้และสิทธิ์ (Users & RBAC)",
    status: "พร้อมใช้งาน (Phase 1)",
    ready: true,
    description: "จัดการบัญชีผู้ใช้ แผนก และสิทธิ์การเข้าถึงระดับ Admin / Manager / Staff",
  },
  {
    key: "documents" as SectionKey,
    title: "2. รับ-ส่งเอกสาร (Documents)",
    status: "กำหนดพัฒนา Phase 2",
    ready: false,
    description: "ออกเลขที่เอกสารอัตโนมัติ (IN/OUT/INT-YYYY-NNNN) และติดตามผู้รับเอกสาร",
  },
  {
    key: "leaves" as SectionKey,
    title: "3. ยื่นใบลาและอนุมัติ (Leave)",
    status: "กำหนดพัฒนา Phase 3",
    ready: false,
    description: "ยื่นคำขอลาออนไลน์ คำนวณวันลาคงเหลือ และอนุมัติตามสายบังคับบัญชา",
  },
  {
    key: "rooms" as SectionKey,
    title: "4. จองห้องประชุม (Meeting Rooms)",
    status: "กำหนดพัฒนา Phase 4",
    ready: false,
    description: "จองห้องประชุมพร้อมระบบป้องกันเวลาชนกันระดับฐานข้อมูล (btree_gist)",
  },
];

export function DashboardPage() {
  const { user } = useAuth();
  const [activeSection, setActiveSection] = useState<SectionKey>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;

    async function loadDashboardData() {
      setLoadError(null);
      try {
        const [healthRes, deptRes] = await Promise.all([
          apiClient.getHealth(),
          apiClient.getDepartments(),
        ]);
        if (cancelled) return;
        setHealth(healthRes);
        setDepartments(deptRes);

        if (user && (user.role === "ADMIN" || user.role === "MANAGER")) {
          const userList = await apiClient.getUsers();
          if (!cancelled) setUsers(userList);
        }

        if (user && user.role === "ADMIN") {
          const auditRes = await apiClient.getAuditLogs(15, 0);
          if (!cancelled) {
            setAuditLogs(auditRes.items);
            setAuditTotal(auditRes.total);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "โหลดข้อมูลไม่สำเร็จ");
        }
      }
    }

    void loadDashboardData();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) {
    return null;
  }

  return (
    <Layout activeSection={activeSection} onSelectSection={setActiveSection}>
      {loadError && <div className="alert-error">{loadError}</div>}

      {activeSection === "overview" && (
        <div className="stack">
          <section className="card profile-banner">
            <div>
              <h2>ยินดีต้อนรับ, {user.full_name}</h2>
              <p className="muted">
                อีเมล: {user.email} • แผนก:{" "}
                {user.department ? `${user.department.code} (${user.department.name})` : "-"}
              </p>
            </div>
            <div className="status-group">
              <span className={`role-badge role-${user.role.toLowerCase()}`}>{user.role}</span>
              <span className={`status-pill ${health?.database === "connected" ? "ok" : "warn"}`}>
                API/DB: {health ? `${health.status} (${health.database})` : "checking..."}
              </span>
            </div>
          </section>

          <section className="stats-grid">
            <div className="card stat-card">
              <div className="stat-label">จำนวนแผนกในระบบ</div>
              <div className="stat-value">{departments.length}</div>
            </div>
            {(user.role === "ADMIN" || user.role === "MANAGER") && (
              <div className="card stat-card">
                <div className="stat-label">ผู้ใช้ในขอบเขตสิทธิ์</div>
                <div className="stat-value">{users.length}</div>
              </div>
            )}
            {user.role === "ADMIN" && (
              <div className="card stat-card">
                <div className="stat-label">บันทึก Audit Log ทั้งหมด</div>
                <div className="stat-value">{auditTotal}</div>
              </div>
            )}
          </section>

          <section>
            <h3 className="section-heading">โมดูลหลักของระบบ e-Office</h3>
            <div className="modules-grid">
              {MODULE_CARDS.map((mod) => {
                const canOpen =
                  mod.key !== "users" || user.role === "ADMIN" || user.role === "MANAGER";
                return (
                  <article key={mod.key} className="card module-card">
                    <div className="module-header">
                      <h4>{mod.title}</h4>
                      <span className={`status-pill ${mod.ready ? "ok" : "muted-pill"}`}>
                        {mod.status}
                      </span>
                    </div>
                    <p className="muted">{mod.description}</p>
                    {canOpen && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => setActiveSection(mod.key)}
                      >
                        เปิดดูรายละเอียด
                      </button>
                    )}
                  </article>
                );
              })}

              {user.role === "ADMIN" && (
                <article className="card module-card">
                  <div className="module-header">
                    <h4>5. ประวัติการทำงาน (Audit Log)</h4>
                    <span className="status-pill ok">พร้อมใช้งาน (Admin)</span>
                  </div>
                  <p className="muted">
                    ตรวจสอบบันทึกการเข้าสู่ระบบ การสร้าง/แก้ไขผู้ใช้ และกิจกรรมสำคัญทั้งหมด
                  </p>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setActiveSection("audit")}
                  >
                    เปิดดู Audit Log
                  </button>
                </article>
              )}
            </div>
          </section>
        </div>
      )}

      {activeSection === "users" && (
        <section className="card">
          <div className="section-header">
            <div>
              <h2>รายชื่อผู้ใช้ในขอบเขตสิทธิ์ ({users.length})</h2>
              <p className="muted">
                {user.role === "ADMIN"
                  ? "Admin สามารถมองเห็นผู้ใช้ทุกแผนกในระบบ"
                  : "Manager สามารถมองเห็นสมาชิกในแผนกและลูกน้องภายใต้การดูแล"}
              </p>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ชื่อ-นามสกุล</th>
                  <th>อีเมล</th>
                  <th>สิทธิ์</th>
                  <th>แผนก</th>
                  <th>สถานะ</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>
                      <span className={`role-badge role-${u.role.toLowerCase()}`}>{u.role}</span>
                    </td>
                    <td>{u.department ? `${u.department.code} — ${u.department.name}` : "-"}</td>
                    <td>{u.is_active ? "ใช้งานอยู่" : "ระงับการใช้งาน"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {activeSection === "audit" && user.role === "ADMIN" && (
        <section className="card">
          <div className="section-header">
            <div>
              <h2>ประวัติการทำงานระบบ (Audit Logs)</h2>
              <p className="muted">แสดงรายการล่าสุด 15 รายการจากทั้งหมด {auditTotal} รายการ</p>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>เวลา</th>
                  <th>Action</th>
                  <th>Entity</th>
                  <th>IP</th>
                </tr>
              </thead>
              <tbody>
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td>{new Date(log.created_at).toLocaleString("th-TH")}</td>
                    <td>
                      <code>{log.action}</code>
                    </td>
                    <td>{log.entity_type}</td>
                    <td>{log.ip_address ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {(activeSection === "documents" ||
        activeSection === "leaves" ||
        activeSection === "rooms") && (
        <section className="card placeholder-card">
          <h2>
            {activeSection === "documents" && "ระบบรับ-ส่งเอกสาร (Documents)"}
            {activeSection === "leaves" && "ระบบยื่นใบลาและอนุมัติ (Leave Requests)"}
            {activeSection === "rooms" && "ระบบจองห้องประชุม (Meeting Rooms)"}
          </h2>
          <p className="muted">
            โครงสร้างฐานข้อมูลและโมเดลของโมดูลนี้พร้อมแล้วใน Phase 1 ส่วน API และหน้าจอจัดการจะเปิดใช้งานใน
            Phase ถัดไปตามแผนใน ARCHITECTURE.md
          </p>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setActiveSection("overview")}
          >
            กลับไปหน้าภาพรวม
          </button>
        </section>
      )}
    </Layout>
  );
}
