import type { UserRole } from "../../api/client";

export type BadgeTone = "pending" | "approved" | "rejected" | "neutral" | "accent";

interface StatusBadgeProps {
  label: string;
  tone: BadgeTone;
  withDot?: boolean;
}

export function StatusBadge({ label, tone, withDot = true }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-${tone}`}>
      {withDot && <span className="status-dot" aria-hidden="true" />}
      <span>{label}</span>
    </span>
  );
}

export const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: "ผู้ดูแลระบบ",
  MANAGER: "ผู้บริหาร / หัวหน้าหน่วยงาน",
  STAFF: "อาจารย์ / บุคลากร",
};

export function RoleBadge({ role }: { role: UserRole }) {
  const map: Record<UserRole, { label: string; className: string }> = {
    ADMIN: { label: ROLE_LABELS.ADMIN, className: "role-admin" },
    MANAGER: { label: ROLE_LABELS.MANAGER, className: "role-manager" },
    STAFF: { label: ROLE_LABELS.STAFF, className: "role-staff" },
  };
  const cfg = map[role];
  return (
    <span className={`role-badge ${cfg.className}`} title={role}>
      {cfg.label}
    </span>
  );
}

export function getAuditActionTone(action: string): BadgeTone {
  const upper = action.toUpperCase();
  if (
    upper.includes("FAILED") ||
    upper.includes("REJECT") ||
    upper.includes("CANCEL") ||
    upper.includes("DELETE") ||
    upper.includes("RETURN")
  ) {
    return "rejected";
  }
  if (
    upper.includes("CREATED") ||
    upper.includes("APPROVED") ||
    upper.includes("REGISTER") ||
    upper.includes("SENT") ||
    upper.includes("SEEDED") ||
    upper.includes("UPLOADED")
  ) {
    return "approved";
  }
  if (
    upper.includes("UPDATED") ||
    upper.includes("PENDING") ||
    upper.includes("ACTION") ||
    upper.includes("ENDORSED")
  ) {
    return "pending";
  }
  return "neutral";
}
