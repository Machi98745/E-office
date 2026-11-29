import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";

import { ApiError } from "../api/client";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

type AuthMode = "login" | "register";

export function LoginPage() {
  const { isAuthenticated, isLoading, login, register } = useAuth();
  const toast = useToast();

  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("admin@eoffice.local");
  const [password, setPassword] = useState("Admin1234!");
  const [showPassword, setShowPassword] = useState(false);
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
        toast.success("เข้าสู่ระบบสำเร็จ", "ยินดีต้อนรับสู่ E-Office Workspace");
      } else {
        await register(fullName.trim(), email.trim(), password);
        toast.success("ลงทะเบียนสำเร็จ", "สร้างบัญชีพนักงาน (STAFF) และเข้าสู่ระบบแล้ว");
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

  function fillDemoAccount(demoEmail: string, demoPassword: string, label: string) {
    setMode("login");
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
    toast.info(`เลือกบัญชีทดสอบ ${label}`, demoEmail);
  }

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <div className="auth-card">
          <div className="auth-header">
            <div className="brand-mark large">eO</div>
            <h1>E-Office Workspace</h1>
            <p>ระบบสำนักงานอิเล็กทรอนิกส์สำหรับองค์กรยุคใหม่</p>
          </div>

          <div className="segmented-tabs" role="tablist" aria-label="เลือกวิธีเข้าใช้งาน">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={`segmented-tab ${mode === "login" ? "active" : ""}`}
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
              className={`segmented-tab ${mode === "register" ? "active" : ""}`}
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
            <div className="alert-banner error" role="alert">
              <AlertCircle size={17} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={(e) => void handleSubmit(e)} className="form-stack">
            {mode === "register" && (
              <label className="field">
                <span>ชื่อ-นามสกุล</span>
                <div className="input-with-icon">
                  <UserIcon size={16} className="input-icon" aria-hidden="true" />
                  <input
                    type="text"
                    required
                    minLength={1}
                    placeholder="เช่น สมชาย ใจดี"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>
              </label>
            )}

            <label className="field">
              <span>อีเมลองค์กร</span>
              <div className="input-with-icon">
                <Mail size={16} className="input-icon" aria-hidden="true" />
                <input
                  type="email"
                  required
                  autoComplete="email"
                  placeholder="name@eoffice.local"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </label>

            <label className="field">
              <span>รหัสผ่าน</span>
              <div className="input-with-icon has-trailing">
                <Lock size={16} className="input-icon" aria-hidden="true" />
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={mode === "register" ? 8 : 1}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  placeholder={mode === "register" ? "อย่างน้อย 8 ตัวอักษร" : "กรอกรหัสผ่าน"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="input-trailing-btn"
                  aria-label={showPassword ? "ซ่อนรหัสผ่าน" : "แสดงรหัสผ่าน"}
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </label>

            <button type="submit" className="btn btn-primary btn-lg full-width" disabled={submitting}>
              <span>
                {submitting
                  ? "กำลังดำเนินการ..."
                  : mode === "login"
                    ? "เข้าสู่ระบบ"
                    : "สร้างบัญชีพนักงาน (STAFF)"}
              </span>
              {!submitting && <ArrowRight size={16} />}
            </button>
          </form>

          <div className="demo-panel">
            <div className="demo-panel-header">
              <ShieldCheck size={15} />
              <span>บัญชีทดสอบ (Demo Accounts)</span>
            </div>
            <div className="demo-grid">
              <button
                type="button"
                className="demo-chip"
                onClick={() => fillDemoAccount("admin@eoffice.local", "Admin1234!", "Admin")}
              >
                <strong>Admin</strong>
                <span>IT Dept</span>
              </button>
              <button
                type="button"
                className="demo-chip"
                onClick={() => fillDemoAccount("manager@eoffice.local", "Manager1234!", "Manager")}
              >
                <strong>Manager</strong>
                <span>ENG Dept</span>
              </button>
              <button
                type="button"
                className="demo-chip"
                onClick={() => fillDemoAccount("staff@eoffice.local", "Staff1234!", "Staff")}
              >
                <strong>Staff</strong>
                <span>ENG Dept</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
