import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  Building2,
  CalendarClock,
  ChevronDown,
  DoorOpen,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";

import {
  apiClient,
  type AuditLogItem,
  type HealthResponse,
  type UserRole,
} from "../api/client";
import { useAuth } from "../context/AuthContext";
import { getAuditActionTone, ROLE_LABELS, RoleBadge, StatusBadge } from "./ui/StatusBadge";
import { useToast } from "./ui/ToastProvider";

interface NavItem {
  to: string;
  label: string;
  group: "workspace" | "org" | "modules" | "security";
  icon: typeof LayoutDashboard;
  allowedRoles?: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "ภาพรวมมหาวิทยาลัย", group: "workspace", icon: LayoutDashboard },
  { to: "/documents", label: "สารบรรณ / รับ-ส่งเอกสาร", group: "modules", icon: FileText },
  { to: "/leaves", label: "ใบลาออนไลน์", group: "modules", icon: CalendarClock },
  { to: "/rooms", label: "จองห้องประชุมมหาวิทยาลัย", group: "modules", icon: DoorOpen },
  {
    to: "/users",
    label: "บุคลากรและสิทธิ์",
    group: "org",
    icon: Users,
    allowedRoles: ["ADMIN", "MANAGER"],
  },
  { to: "/departments", label: "คณะ / สำนัก / กอง", group: "org", icon: Building2 },
  {
    to: "/audit-logs",
    label: "ประวัติการทำงาน (Audit Log)",
    group: "security",
    icon: ShieldCheck,
    allowedRoles: ["ADMIN"],
  },
];

const GROUP_LABELS: Record<NavItem["group"], string> = {
  workspace: "พื้นที่ทำงาน",
  modules: "ระบบสารบรรณและงานบริหาร",
  org: "โครงสร้างมหาวิทยาลัย",
  security: "ความปลอดภัยและตรวจสอบ",
};

const ROUTE_META: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "ภาพรวมระบบ UniOffice",
    subtitle: "ระบบ e-Office มหาวิทยาลัย — สารบรรณอิเล็กทรอนิกส์ ใบลา และจองห้องประชุม",
  },
  "/documents": {
    title: "สารบรรณอิเล็กทรอนิกส์ (รับ-ส่งเอกสาร & เกษียณหนังสือ)",
    subtitle: "ออกเลขทะเบียน พ.ศ. และเลขที่หนังสือ อว พร้อมแนบ PDF และเสนอลงนามหลายลำดับขั้น",
  },
  "/leaves": {
    title: "ระบบใบลาออนไลน์ตามระเบียบมหาวิทยาลัย",
    subtitle: "ลาป่วย ลากิจส่วนตัว ลาพักผ่อน ลาไปราชการ พร้อมแนบเอกสารและอนุมัติตามสายบังคับบัญชา",
  },
  "/rooms": {
    title: "จองห้องประชุมมหาวิทยาลัย",
    subtitle: "ตรวจสอบตารางว่างและจองห้องประชุมพร้อมป้องกันเวลาชนกันระดับฐานข้อมูล",
  },
  "/users": {
    title: "บุคลากรและสิทธิ์การใช้งาน",
    subtitle: "จัดการบัญชีอาจารย์ เจ้าหน้าที่ ผู้บริหาร และตำแหน่งทางวิชาการ/บริหาร",
  },
  "/departments": {
    title: "คณะ / สำนัก / กอง",
    subtitle: "โครงสร้างหน่วยงานภายในมหาวิทยาลัยที่เชื่อมโยงกับสารบรรณและบุคลากร",
  },
  "/audit-logs": {
    title: "ประวัติการทำงานระบบ (Audit Log)",
    subtitle: "บันทึกกิจกรรมสำคัญทั้งหมดในระบบสำหรับการตรวจสอบย้อนหลัง",
  },
};

const SIDEBAR_STORAGE_KEY = "eoffice_sidebar_collapsed";

function getInitials(name: string): string {
  const cleaned = name
    .replace(/^(ศ\.ดร\.|รศ\.ดร\.|ผศ\.ดร\.|ดร\.|อ\.|นาย|นางสาว|นาง)\s*/g, "")
    .trim();
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

interface LayoutProps {
  onRefresh?: () => void;
  isRefreshing?: boolean;
  children: ReactNode;
}

export function Layout({ onRefresh, isRefreshing = false, children }: LayoutProps) {
  const { user, logout } = useAuth();
  const toast = useToast();
  const location = useLocation();
  const navigate = useNavigate();

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    return localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true";
  });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [recentLogs, setRecentLogs] = useState<AuditLogItem[]>([]);

  const notifRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
  }, [collapsed]);

  const loadTopbarMeta = useCallback(async () => {
    if (!user) return;
    try {
      const healthRes = await apiClient.getHealth();
      setHealth(healthRes);
      if (user.role === "ADMIN") {
        const auditRes = await apiClient.getAuditLogs({ limit: 5, offset: 0 });
        setRecentLogs(auditRes.items);
      } else {
        setRecentLogs([]);
      }
    } catch {
      // Best-effort metadata
    }
  }, [user]);

  useEffect(() => {
    void loadTopbarMeta();
  }, [loadTopbarMeta, location.pathname]);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      const target = event.target as Node;
      if (notifRef.current && !notifRef.current.contains(target)) {
        setNotifOpen(false);
      }
      if (profileRef.current && !profileRef.current.contains(target)) {
        setProfileOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  if (!user) {
    return null;
  }

  const visibleItems = NAV_ITEMS.filter(
    (item) => !item.allowedRoles || item.allowedRoles.includes(user.role),
  );

  const groups: NavItem["group"][] = ["workspace", "modules", "org", "security"];
  const pageMeta = ROUTE_META[location.pathname] ?? ROUTE_META["/"];
  const initials = getInitials(user.full_name);

  async function handleLogout() {
    setProfileOpen(false);
    setMobileOpen(false);
    await logout();
    toast.info("ออกจากระบบเรียบร้อยแล้ว", "เซสชันและโทเค็นถูกยกเลิกอย่างปลอดภัย");
    navigate("/login", { replace: true });
  }

  function handleRefreshClick() {
    void loadTopbarMeta();
    if (onRefresh) {
      onRefresh();
    }
  }

  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      {mobileOpen && (
        <div
          className="mobile-backdrop"
          aria-hidden="true"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside className={`sidebar ${mobileOpen ? "mobile-open" : ""}`} aria-label="แถบนำทางหลัก">
        <div className="sidebar-header">
          <button
            type="button"
            className="brand-btn"
            onClick={() => {
              navigate("/");
              setMobileOpen(false);
            }}
            title="UniOffice — ระบบ e-Office มหาวิทยาลัย"
          >
            <span className="brand-mark">
              <GraduationCap size={19} />
            </span>
            {!collapsed && (
              <span className="brand-copy">
                <span className="brand-title">UniOffice</span>
                <span className="brand-subtitle">ระบบ e-Office มหาวิทยาลัย</span>
              </span>
            )}
          </button>

          <button
            type="button"
            className="icon-btn subtle desktop-only"
            aria-label={collapsed ? "ขยายแถบด้านข้าง" : "พับแถบด้านข้าง"}
            title={collapsed ? "ขยายแถบด้านข้าง" : "พับแถบด้านข้าง"}
            onClick={() => setCollapsed((prev) => !prev)}
          >
            {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>

          <button
            type="button"
            className="icon-btn subtle mobile-only"
            aria-label="ปิดเมนู"
            onClick={() => setMobileOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {groups.map((groupKey) => {
            const items = visibleItems.filter((item) => item.group === groupKey);
            if (items.length === 0) return null;
            return (
              <div key={groupKey} className="nav-group">
                {!collapsed && <div className="nav-group-label">{GROUP_LABELS[groupKey]}</div>}
                {items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
                      onClick={() => setMobileOpen(false)}
                      title={collapsed ? item.label : undefined}
                    >
                      <Icon size={18} className="nav-icon" />
                      {!collapsed && <span className="nav-label">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="avatar sm" aria-hidden="true">
              {initials}
            </div>
            {!collapsed && (
              <div className="sidebar-user-info">
                <div className="sidebar-user-name">{user.full_name}</div>
                <div className="sidebar-user-dept">
                  {user.job_title || (user.department ? user.department.name : ROLE_LABELS[user.role])}
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            className="nav-item logout-item"
            onClick={() => void handleLogout()}
            title="ออกจากระบบ"
          >
            <LogOut size={17} className="nav-icon" />
            {!collapsed && <span className="nav-label">ออกจากระบบ</span>}
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-btn mobile-only"
              aria-label="เปิดเมนูนำทาง"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={20} />
            </button>
            <div className="topbar-heading">
              <h1 className="topbar-title">{pageMeta.title}</h1>
              <p className="topbar-subtitle">{pageMeta.subtitle}</p>
            </div>
          </div>

          <div className="topbar-actions">
            <div className="desktop-only">
              <StatusBadge
                label={health?.database === "connected" ? "API & DB เชื่อมต่อแล้ว" : "กำลังตรวจสถานะ"}
                tone={health?.database === "connected" ? "approved" : "pending"}
              />
            </div>

            <button
              type="button"
              className="icon-btn"
              aria-label="รีเฟรชข้อมูล"
              title="รีเฟรชข้อมูล"
              disabled={isRefreshing}
              onClick={handleRefreshClick}
            >
              <RefreshCw size={17} className={isRefreshing ? "spin" : ""} />
            </button>

            <div className="popover-anchor" ref={notifRef}>
              <button
                type="button"
                className="icon-btn notification-btn"
                aria-label="การแจ้งเตือน"
                aria-expanded={notifOpen}
                onClick={() => {
                  setNotifOpen((prev) => !prev);
                  setProfileOpen(false);
                }}
              >
                <Bell size={18} />
                <span className="notif-dot" aria-hidden="true" />
              </button>

              {notifOpen && (
                <div className="popover-menu notif-popover" role="menu">
                  <div className="popover-header">
                    <span className="popover-title">การแจ้งเตือนและสถานะระบบ</span>
                    <StatusBadge
                      label={health?.database === "connected" ? "ปกติ" : "ตรวจสอบ"}
                      tone={health?.database === "connected" ? "approved" : "pending"}
                    />
                  </div>
                  <div className="popover-list">
                    {user.role === "ADMIN" && recentLogs.length > 0 ? (
                      recentLogs.slice(0, 5).map((log) => (
                        <div key={log.id} className="notif-row">
                          <div className="notif-row-top">
                            <StatusBadge label={log.action} tone={getAuditActionTone(log.action)} />
                            <span className="notif-time">
                              {new Date(log.created_at).toLocaleTimeString("th-TH", {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </span>
                          </div>
                          <div className="notif-meta">
                            {log.actor_name ?? log.actor_email ?? "ระบบ"} • {log.entity_type}
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="notif-row">
                        <div className="notif-row-top">
                          <StatusBadge label="เชื่อมต่อฐานข้อมูลแล้ว" tone="approved" />
                        </div>
                        <div className="notif-meta">
                          เข้าใช้งานด้วยสิทธิ์ {ROLE_LABELS[user.role]} — ข้อมูลทุกโมดูลบันทึกจริงใน
                          PostgreSQL
                        </div>
                      </div>
                    )}
                  </div>
                  {user.role === "ADMIN" && (
                    <div className="popover-footer">
                      <button
                        type="button"
                        className="btn-link"
                        onClick={() => {
                          setNotifOpen(false);
                          navigate("/audit-logs");
                        }}
                      >
                        ดูประวัติการทำงานทั้งหมด
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="popover-anchor" ref={profileRef}>
              <button
                type="button"
                className="profile-trigger"
                aria-label="เมนูโปรไฟล์ผู้ใช้"
                aria-expanded={profileOpen}
                onClick={() => {
                  setProfileOpen((prev) => !prev);
                  setNotifOpen(false);
                }}
              >
                <span className="avatar sm" aria-hidden="true">
                  {initials}
                </span>
                <span className="profile-trigger-text desktop-only">
                  <span className="profile-name">{user.full_name}</span>
                  <span className="profile-role">
                    {user.job_title || ROLE_LABELS[user.role]}
                  </span>
                </span>
                <ChevronDown size={15} className="muted-icon desktop-only" />
              </button>

              {profileOpen && (
                <div className="popover-menu profile-popover" role="menu">
                  <div className="profile-popover-head">
                    <div className="avatar md" aria-hidden="true">
                      {initials}
                    </div>
                    <div>
                      <div className="profile-popover-name">{user.full_name}</div>
                      <div className="profile-popover-email">{user.email}</div>
                      <div className="profile-popover-tags">
                        <RoleBadge role={user.role} />
                        {user.department && (
                          <span className="dept-chip">{user.department.code}</span>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="popover-divider" />
                  <div className="profile-popover-info">
                    <span>ตำแหน่ง</span>
                    <strong>{user.job_title ?? "—"}</strong>
                  </div>
                  <div className="profile-popover-info">
                    <span>คณะ / สำนัก / กอง</span>
                    <strong>
                      {user.department
                        ? `${user.department.code} — ${user.department.name}`
                        : "ยังไม่ระบุ"}
                    </strong>
                  </div>
                  <div className="popover-divider" />
                  <button
                    type="button"
                    className="popover-action danger"
                    onClick={() => void handleLogout()}
                  >
                    <LogOut size={16} />
                    <span>ออกจากระบบ</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="content">{children}</main>
      </div>
    </div>
  );
}
