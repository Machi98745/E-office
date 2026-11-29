import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";

import type { UserRole } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface ProtectedRouteProps {
  children: ReactNode;
  allowedRoles?: UserRole[];
}

export function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const { user, isLoading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="loading-screen">
        <div className="loading-card">
          <div className="brand-mark large">eO</div>
          <div className="spinner" />
          <p>กำลังตรวจสอบสิทธิ์การใช้งาน...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="loading-screen">
        <div className="surface-card access-denied">
          <div className="empty-state-icon">
            <ShieldAlert size={24} />
          </div>
          <h2>ไม่มีสิทธิ์เข้าถึงส่วนนี้</h2>
          <p className="muted">บัญชีของคุณมีสิทธิ์ระดับ {user.role} ซึ่งไม่สามารถเข้าถึงหน้านี้ได้</p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
