import type { ReactNode } from "react";

import type { UserRole } from "../api/client";
import { useAuth } from "../context/AuthContext";

export type SectionKey =
  | "overview"
  | "users"
  | "documents"
  | "leaves"
  | "rooms"
  | "audit";

interface NavItem {
  key: SectionKey;
  label: string;
  phaseBadge?: string;
  allowedRoles?: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { key: "overview", label: "ภาพรวมระบบ (Dashboard)" },
  {
    key: "users",
    label: "ผู้ใช้และสิทธิ์ (Users & RBAC)",
    allowedRoles: ["ADMIN", "MANAGER"],
  },
  { key: "documents", label: "รับ-ส่งเอกสาร (Documents)", phaseBadge: "Phase 2" },
  { key: "leaves", label: "ยื่นใบลาและอนุมัติ (Leave)", phaseBadge: "Phase 3" },
  { key: "rooms", label: "จองห้องประชุม (Rooms)", phaseBadge: "Phase 4" },
  { key: "audit", label: "ประวัติการทำงาน (Audit Log)", allowedRoles: ["ADMIN"] },
];

interface LayoutProps {
  activeSection: SectionKey;
  onSelectSection: (section: SectionKey) => void;
  children: ReactNode;
}

export function Layout({ activeSection, onSelectSection, children }: LayoutProps) {
  const { user, logout } = useAuth();

  if (!user) {
    return null;
  }

  const visibleItems = NAV_ITEMS.filter(
    (item) => !item.allowedRoles || item.allowedRoles.includes(user.role),
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">eO</div>
          <div>
            <div className="brand-title">E-Office System</div>
            <div className="brand-subtitle">Phase 1 Foundation</div>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Main navigation">
          {visibleItems.map((item) => {
            const isActive = activeSection === item.key;
            return (
              <button
                key={item.key}
                type="button"
                className={`nav-item ${isActive ? "active" : ""}`}
                onClick={() => onSelectSection(item.key)}
              >
                <span>{item.label}</span>
                {item.phaseBadge && <span className="phase-pill">{item.phaseBadge}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="user-card">
            <div className="user-name">{user.full_name}</div>
            <div className="user-email">{user.email}</div>
            <span className={`role-badge role-${user.role.toLowerCase()}`}>{user.role}</span>
          </div>
          <button type="button" className="btn btn-secondary full-width" onClick={() => void logout()}>
            ออกจากระบบ
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div>
            <h1 className="topbar-title">ระบบสำนักงานอิเล็กทรอนิกส์ (e-Office)</h1>
            <p className="topbar-subtitle">
              แผนก: {user.department ? `${user.department.code} — ${user.department.name}` : "ยังไม่ระบุแผนก"}
            </p>
          </div>
          <div className="topbar-meta">
            <span className={`role-badge role-${user.role.toLowerCase()}`}>{user.role}</span>
          </div>
        </header>

        <main className="content">{children}</main>
      </div>
    </div>
  );
}
