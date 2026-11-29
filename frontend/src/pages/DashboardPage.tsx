import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CalendarClock,
  DoorOpen,
  FileText,
  ShieldCheck,
  Users,
} from "lucide-react";

import {
  apiClient,
  type AuditLogItem,
  type DashboardSummary,
} from "../api/client";
import { Layout } from "../components/Layout";
import { KpiSkeleton } from "../components/ui/Skeleton";
import { getAuditActionTone, RoleBadge, StatusBadge } from "../components/ui/StatusBadge";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

export function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [recentLogs, setRecentLogs] = useState<AuditLogItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(
    async (manual = false) => {
      if (!user) return;
      if (manual) setIsRefreshing(true);
      setError(null);
      try {
        const sumRes = await apiClient.getDashboardSummary();
        setSummary(sumRes);
        if (user.role === "ADMIN") {
          const logsRes = await apiClient.getAuditLogs({ limit: 6, offset: 0 });
          setRecentLogs(logsRes.items);
        } else {
          setRecentLogs([]);
        }
        if (manual) {
          toast.success("อัปเดตข้อมูลล่าสุดแล้ว");
        }
      } catch (err) {
        const msg = err instanceof Error ? err.message : "โหลดข้อมูลสรุปไม่สำเร็จ";
        setError(msg);
        if (manual) toast.error("รีเฟรชไม่สำเร็จ", msg);
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
      }
    },
    [user, toast],
  );

  useEffect(() => {
    setIsLoading(true);
    void loadSummary(false);
  }, [loadSummary]);

  if (!user) return null;

  const moduleLinks = [
    {
      to: "/documents",
      icon: FileText,
      title: "รับ-ส่งเอกสาร (Documents)",
      badge: `${summary?.documents_count ?? 0} เอกสาร`,
      tone: "accent" as const,
      desc: "ออกเลขที่เอกสารอัตโนมัติ (IN/OUT/INT) ส่งต่อ และติดตามการรับทราบ",
    },
    {
      to: "/leaves",
      icon: CalendarClock,
      title: "ยื่นใบลาและอนุมัติ (Leave)",
      badge: `${summary?.pending_leaves_count ?? 0} รออนุมัติ`,
      tone: (summary?.pending_leaves_count ?? 0) > 0 ? ("pending" as const) : ("approved" as const),
      desc: "ตรวจโควตาวันลา ยื่นใบลาออนไลน์ และอนุมัติตามสายบังคับบัญชา",
    },
    {
      to: "/rooms",
      icon: DoorOpen,
      title: "จองห้องประชุม (Rooms)",
      badge: `${summary?.upcoming_bookings_count ?? 0} รายการจอง`,
      tone: "approved" as const,
      desc: "เลือกห้องประชุม ตรวจสอบตารางว่าง และป้องกันเวลาชนกันระดับฐานข้อมูล",
    },
    {
      to: "/departments",
      icon: Building2,
      title: "แผนกและหน่วยงาน",
      badge: `${summary?.departments_count ?? 0} แผนก`,
      tone: "neutral" as const,
      desc: "โครงสร้างแผนกในองค์กรที่เชื่อมโยงกับผู้ใช้และเอกสาร",
    },
  ];

  return (
    <Layout onRefresh={() => void loadSummary(true)} isRefreshing={isRefreshing}>
      <div className="stack-lg">
        {error && (
          <div className="alert-banner error" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        <section className="surface-card welcome-card">
          <div className="welcome-copy">
            <div className="welcome-eyebrow">
              <RoleBadge role={user.role} />
              {user.department && (
                <span className="dept-chip">
                  {user.department.code} — {user.department.name}
                </span>
              )}
            </div>
            <h2 className="welcome-title">สวัสดี, {user.full_name}</h2>
            <p className="card-subtitle">
              บัญชี {user.email} • ทุกโมดูลเชื่อมต่อและบันทึกข้อมูลลงฐานข้อมูล PostgreSQL จริง
            </p>
          </div>
          <div className="welcome-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => navigate("/documents")}
            >
              <FileText size={16} />
              <span>จัดการเอกสาร</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate("/leaves")}
            >
              <CalendarClock size={16} />
              <span>ยื่น/ตรวจใบลา</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate("/rooms")}
            >
              <DoorOpen size={16} />
              <span>จองห้องประชุม</span>
            </button>
          </div>
        </section>

        {isLoading ? (
          <KpiSkeleton count={4} />
        ) : (
          <section className="kpi-grid" aria-label="ตัวเลขสำคัญของระบบ">
            <article className="surface-card kpi-card clickable-card" onClick={() => navigate("/documents")}>
              <div className="kpi-top">
                <span className="kpi-label">เอกสารในระบบ</span>
                <span className="kpi-icon accent">
                  <FileText size={18} />
                </span>
              </div>
              <div className="kpi-value">{summary?.documents_count ?? 0}</div>
              <div className="kpi-foot">ออกเลขที่อัตโนมัติครบ IN / OUT / INT</div>
            </article>

            <article className="surface-card kpi-card clickable-card" onClick={() => navigate("/leaves")}>
              <div className="kpi-top">
                <span className="kpi-label">ใบลารออนุมัติ</span>
                <span className="kpi-icon pending">
                  <CalendarClock size={18} />
                </span>
              </div>
              <div className="kpi-value">{summary?.pending_leaves_count ?? 0}</div>
              <div className="kpi-foot">ใบลาของฉันทั้งหมด {summary?.my_leaves_count ?? 0} รายการ</div>
            </article>

            <article className="surface-card kpi-card clickable-card" onClick={() => navigate("/rooms")}>
              <div className="kpi-top">
                <span className="kpi-label">การจองห้องประชุม</span>
                <span className="kpi-icon approved">
                  <DoorOpen size={18} />
                </span>
              </div>
              <div className="kpi-value">{summary?.upcoming_bookings_count ?? 0}</div>
              <div className="kpi-foot">ห้องประชุมพร้อมใช้งาน {summary?.active_rooms_count ?? 0} ห้อง</div>
            </article>

            {user.role === "ADMIN" ? (
              <article className="surface-card kpi-card clickable-card" onClick={() => navigate("/audit-logs")}>
                <div className="kpi-top">
                  <span className="kpi-label">บันทึก Audit Log</span>
                  <span className="kpi-icon neutral">
                    <ShieldCheck size={18} />
                  </span>
                </div>
                <div className="kpi-value">{summary?.audit_logs_count ?? 0}</div>
                <div className="kpi-foot">ผู้ใช้ใช้งานอยู่ {summary?.active_users_count ?? 0} / {summary?.users_count ?? 0} คน</div>
              </article>
            ) : (
              <article
                className="surface-card kpi-card clickable-card"
                onClick={() => navigate(user.role === "MANAGER" ? "/users" : "/departments")}
              >
                <div className="kpi-top">
                  <span className="kpi-label">
                    {user.role === "MANAGER" ? "สมาชิกในทีม/แผนก" : "แผนกในองค์กร"}
                  </span>
                  <span className="kpi-icon neutral">
                    {user.role === "MANAGER" ? <Users size={18} /> : <Building2 size={18} />}
                  </span>
                </div>
                <div className="kpi-value">
                  {user.role === "MANAGER"
                    ? (summary?.users_count ?? 0)
                    : (summary?.departments_count ?? 0)}
                </div>
                <div className="kpi-foot">
                  {user.role === "MANAGER"
                    ? `ใช้งานอยู่ ${summary?.active_users_count ?? 0} บัญชี`
                    : "โครงสร้างแผนกทั้งหมดในระบบ"}
                </div>
              </article>
            )}
          </section>
        )}

        <section className="stack-md">
          <div className="section-heading-row">
            <h3 className="section-heading">โมดูลการทำงานทั้งหมด</h3>
            <span className="muted-sm">ทุกหน้าบันทึกและอ่านข้อมูลจากฐานข้อมูลจริง</span>
          </div>
          <div className="modules-grid">
            {moduleLinks.map((mod) => {
              const Icon = mod.icon;
              return (
                <article key={mod.to} className="surface-card module-card">
                  <div className="module-card-top">
                    <span className="module-icon-box">
                      <Icon size={19} />
                    </span>
                    <StatusBadge label={mod.badge} tone={mod.tone} />
                  </div>
                  <h4 className="module-title">{mod.title}</h4>
                  <p className="module-desc">{mod.desc}</p>
                  <div className="module-card-foot">
                    <button
                      type="button"
                      className="btn-link"
                      onClick={() => navigate(mod.to)}
                    >
                      <span>เปิดใช้งาน</span>
                      <ArrowRight size={15} />
                    </button>
                  </div>
                </article>
              );
            })}

            {(user.role === "ADMIN" || user.role === "MANAGER") && (
              <article className="surface-card module-card">
                <div className="module-card-top">
                  <span className="module-icon-box">
                    <Users size={19} />
                  </span>
                  <StatusBadge label={`${summary?.users_count ?? 0} ผู้ใช้`} tone="approved" />
                </div>
                <h4 className="module-title">ผู้ใช้และสิทธิ์ (Users & RBAC)</h4>
                <p className="module-desc">จัดการบัญชีองค์กร แบ่งสิทธิ์ Admin / Manager / Staff</p>
                <div className="module-card-foot">
                  <button type="button" className="btn-link" onClick={() => navigate("/users")}>
                    <span>เปิดใช้งาน</span>
                    <ArrowRight size={15} />
                  </button>
                </div>
              </article>
            )}

            {user.role === "ADMIN" && (
              <article className="surface-card module-card">
                <div className="module-card-top">
                  <span className="module-icon-box">
                    <ShieldCheck size={19} />
                  </span>
                  <StatusBadge label="Admin Only" tone="approved" />
                </div>
                <h4 className="module-title">ประวัติการทำงาน (Audit Log)</h4>
                <p className="module-desc">
                  ตรวจสอบประวัติการเข้าสู่ระบบ สร้างเอกสาร อนุมัติใบลา และจองห้องประชุม
                </p>
                <div className="module-card-foot">
                  <button
                    type="button"
                    className="btn-link"
                    onClick={() => navigate("/audit-logs")}
                  >
                    <span>เปิดดู Audit Log</span>
                    <ArrowRight size={15} />
                  </button>
                </div>
              </article>
            )}
          </div>
        </section>

        {user.role === "ADMIN" && recentLogs.length > 0 && (
          <section className="surface-card">
            <div className="section-bar compact">
              <div>
                <h3 className="card-title">กิจกรรมล่าสุดในระบบ</h3>
                <p className="card-subtitle">บันทึกล่าสุดจากฐานข้อมูลจริง</p>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => navigate("/audit-logs")}
              >
                ดูทั้งหมด ({summary?.audit_logs_count ?? recentLogs.length})
              </button>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>เวลา</th>
                    <th>ผู้ทำรายการ</th>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>IP</th>
                  </tr>
                </thead>
                <tbody>
                  {recentLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="nowrap muted">
                        {new Date(log.created_at).toLocaleString("th-TH", {
                          dateStyle: "short",
                          timeStyle: "medium",
                        })}
                      </td>
                      <td>
                        <div className="cell-primary">{log.actor_name ?? "ระบบ"}</div>
                        {log.actor_email && <div className="cell-secondary">{log.actor_email}</div>}
                      </td>
                      <td>
                        <StatusBadge label={log.action} tone={getAuditActionTone(log.action)} />
                      </td>
                      <td>
                        <code className="code-pill">{log.entity_type}</code>
                      </td>
                      <td className="muted nowrap">{log.ip_address ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </div>
    </Layout>
  );
}
