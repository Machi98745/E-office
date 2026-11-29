import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

type AuthMode = "login" | "register";

export function LoginPage() {
  const { isAuthenticated, isLoading, login, register } = useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("admin@eoffice.local");
  const [password, setPassword] = useState("Admin1234!");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isLoading && isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(fullName.trim(), email.trim(), password);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้ กรุณาลองใหม่อีกครั้ง");
      }
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemoAccount(demoEmail: string, demoPassword: string) {
    setMode("login");
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <div className="brand-logo large">eO</div>
          <h1>E-Office System</h1>
          <p>ระบบสำนักงานอิเล็กทรอนิกส์ — เข้าสู่ระบบด้วยบัญชีองค์กร</p>
        </div>

        <div className="tab-group" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "login"}
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            เข้าสู่ระบบ
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "register"}
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => {
              setMode("register");
              setEmail("");
              setPassword("");
              setError(null);
            }}
          >
            ลงทะเบียน (Staff)
          </button>
        </div>

        {error && (
          <div className="alert-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="auth-form">
          {mode === "register" && (
            <label className="field">
              <span>ชื่อ-นามสกุล</span>
              <input
                type="text"
                required
                minLength={1}
                placeholder="เช่น สมชาย ใจดี"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </label>
          )}

          <label className="field">
            <span>อีเมล</span>
            <input
              type="email"
              required
              autoComplete="email"
              placeholder="name@eoffice.local"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>

          <label className="field">
            <span>รหัสผ่าน</span>
            <input
              type="password"
              required
              minLength={mode === "register" ? 8 : 1}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              placeholder={mode === "register" ? "อย่างน้อย 8 ตัวอักษร" : "กรอกรหัสผ่าน"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          <button type="submit" className="btn btn-primary full-width" disabled={submitting}>
            {submitting
              ? "กำลังดำเนินการ..."
              : mode === "login"
                ? "เข้าสู่ระบบ"
                : "สร้างบัญชีพนักงาน (STAFF)"}
          </button>
        </form>

        <div className="demo-box">
          <div className="demo-title">บัญชีทดสอบ (Demo Accounts)</div>
          <div className="demo-buttons">
            <button
              type="button"
              className="btn-chip"
              onClick={() => fillDemoAccount("admin@eoffice.local", "Admin1234!")}
            >
              Admin
            </button>
            <button
              type="button"
              className="btn-chip"
              onClick={() => fillDemoAccount("manager@eoffice.local", "Manager1234!")}
            >
              Manager
            </button>
            <button
              type="button"
              className="btn-chip"
              onClick={() => fillDemoAccount("staff@eoffice.local", "Staff1234!")}
            >
              Staff
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
