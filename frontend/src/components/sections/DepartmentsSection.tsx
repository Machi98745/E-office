import { useMemo, useState, type FormEvent } from "react";
import { Building2, Plus, Search, X } from "lucide-react";

import { apiClient, ApiError, type Department, type User } from "../../api/client";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";
import { TableSkeleton } from "../ui/Skeleton";
import { useToast } from "../ui/ToastProvider";

interface DepartmentsSectionProps {
  currentUser: User;
  departments: Department[];
  users: User[];
  isLoading: boolean;
  onChanged: () => Promise<void>;
}

export function DepartmentsSection({
  currentUser,
  departments,
  users,
  isLoading,
  onChanged,
}: DepartmentsSectionProps) {
  const toast = useToast();
  const isAdmin = currentUser.role === "ADMIN";

  const [query, setQuery] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const memberCountByDept = useMemo(() => {
    const counts = new Map<string, number>();
    for (const u of users) {
      if (u.department_id) {
        counts.set(u.department_id, (counts.get(u.department_id) ?? 0) + 1);
      }
    }
    return counts;
  }, [users]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return departments;
    return departments.filter(
      (d) => d.code.toLowerCase().includes(q) || d.name.toLowerCase().includes(q),
    );
  }, [departments, query]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const created = await apiClient.createDepartment({
        code: code.trim().toUpperCase(),
        name: name.trim(),
      });
      toast.success("เพิ่มแผนกใหม่สำเร็จ", `${created.code} — ${created.name}`);
      setModalOpen(false);
      setCode("");
      setName("");
      await onChanged();
    } catch (err) {
      toast.error(
        "เพิ่มแผนกไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "กรุณาตรวจสอบรหัสแผนกแล้วลองใหม่",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="stack-lg">
      <section className="surface-card">
        <div className="section-bar">
          <div>
            <h2 className="card-title">โครงสร้างแผนกในองค์กร ({filtered.length})</h2>
            <p className="card-subtitle">รายการแผนกทั้งหมดที่เชื่อมโยงกับผู้ใช้และเอกสาร</p>
          </div>
          {isAdmin && (
            <button type="button" className="btn btn-primary" onClick={() => setModalOpen(true)}>
              <Plus size={16} />
              <span>เพิ่มแผนกใหม่</span>
            </button>
          )}
        </div>

        <div className="table-toolbar">
          <div className="search-input-wrap">
            <Search size={16} className="search-icon" aria-hidden="true" />
            <input
              type="search"
              className="search-input"
              placeholder="ค้นหารหัสหรือชื่อแผนก..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="ค้นหาแผนก"
            />
          </div>
          {query && (
            <button type="button" className="btn btn-ghost" onClick={() => setQuery("")}>
              <X size={15} />
              <span>ล้างคำค้น</span>
            </button>
          )}
        </div>

        {isLoading ? (
          <TableSkeleton rows={4} columns={4} />
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<Building2 size={24} />}
            title={query ? "ไม่พบแผนกที่ค้นหา" : "ยังไม่มีข้อมูลแผนก"}
            description={
              query
                ? "ลองค้นหาด้วยรหัสแผนกอื่น เช่น IT, ENG, HR หรือ FIN"
                : "เริ่มต้นสร้างแผนกแรกขององค์กรเพื่อจัดกลุ่มพนักงาน"
            }
            action={
              query ? (
                <button type="button" className="btn btn-secondary" onClick={() => setQuery("")}>
                  ล้างคำค้น
                </button>
              ) : undefined
            }
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>รหัสแผนก</th>
                  <th>ชื่อแผนก</th>
                  {(currentUser.role === "ADMIN" || currentUser.role === "MANAGER") && (
                    <th>สมาชิกในขอบเขต</th>
                  )}
                  <th>วันที่สร้าง</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((dept) => (
                  <tr key={dept.id}>
                    <td>
                      <span className="dept-chip strong">{dept.code}</span>
                    </td>
                    <td className="cell-primary">{dept.name}</td>
                    {(currentUser.role === "ADMIN" || currentUser.role === "MANAGER") && (
                      <td>{memberCountByDept.get(dept.id) ?? 0} คน</td>
                    )}
                    <td className="muted nowrap">
                      {new Date(dept.created_at).toLocaleDateString("th-TH", {
                        day: "2-digit",
                        month: "short",
                        year: "numeric",
                      })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        variant="modal"
        title="เพิ่มแผนกใหม่"
        subtitle="ระบุรหัสแผนก (ภาษาอังกฤษตัวพิมพ์ใหญ่) และชื่อแผนก"
      >
        <form className="form-stack" onSubmit={(e) => void handleCreate(e)}>
          <label className="field">
            <span>รหัสแผนก (Code)</span>
            <input
              type="text"
              required
              maxLength={50}
              placeholder="เช่น OPS, MKT, LEGAL"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
            />
          </label>

          <label className="field">
            <span>ชื่อแผนก</span>
            <input
              type="text"
              required
              maxLength={255}
              placeholder="เช่น Operations & Logistics"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>

          <div className="drawer-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setModalOpen(false)}
            >
              ยกเลิก
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "กำลังบันทึก..." : "บันทึกแผนก"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
