import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  badge?: ReactNode;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, badge, action }: EmptyStateProps) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon" aria-hidden="true">
        {icon}
      </div>
      {badge && <div className="empty-state-badge">{badge}</div>}
      <h3 className="empty-state-title">{title}</h3>
      <p className="empty-state-desc">{description}</p>
      {action && <div className="empty-state-actions">{action}</div>}
    </div>
  );
}
