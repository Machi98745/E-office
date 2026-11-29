import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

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
        <div className="spinner" />
        <p>กำลังตรวจสอบสิทธิ์การใช้งาน...</p>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="access-denied">
        <h2>ไม่มีสิทธิ์เข้าถึงส่วนนี้</h2>
        <p>บัญชีของคุณมีสิทธิ์ระดับ {user.role} ซึ่งไม่สามารถเข้าถึงหน้านี้ได้</p>
      </div>
    );
  }

  return <>{children}</>;
}
