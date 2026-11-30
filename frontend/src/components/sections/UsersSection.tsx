import { useMemo, useState, type FormEvent } from "react";
import { Pencil, Plus, Search, UserPlus, Users as UsersIcon, X } from "lucide-react";

import {
  apiClient,
  ApiError,
  type Department,
  type User,
  type UserRole,
} from "../../api/client";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";
import { TableSkeleton } from "../ui/Skeleton";
import { RoleBadge, StatusBadge } from "../ui/StatusBadge";
import { useToast } from "../ui/ToastProvider";

interface UsersSectionProps {
  currentUser: User;
  users: User[];
  departments: Department[];
  isLoading: boolean;
  onChanged: () => Promise<void>;
}

export function UsersSection({
  currentUser,
  users,
  departments,
  isLoading,
  onChanged,
}: UsersSectionProps) {
  const toast = useToast();
  const isAdmin = currentUser.role === "ADMIN";

  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<"ALL" | UserRole>("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "ACTIVE" | "INACTIVE">("ALL");

  // Create drawer state
  const [createOpen, setCreateOpen] = useState(false);
  const [newFullName, setNewFullName] = useState("");
  const [newJobTitle, setNewJobTitle] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("STAFF");
  const [newDeptId, setNewDeptId] = useState("");
  const [newManagerId, setNewManagerId] = useState("");
  const [submittingCreate, setSubmittingCreate] = useState(false);

  // Edit drawer state
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [editFullName, setEditFullName] = useState("");
  const [editJobTitle, setEditJobTitle] = useState("");
  const [editRole, setEditRole] = useState<UserRole>("STAFF");
  const [editDeptId, setEditDeptId] = useState("");
  const [editManagerId, setEditManagerId] = useState("");
  const [editActive, setEditActive] = useState(true);
  const [submittingEdit, setSubmittingEdit] = useState(false);

  const filteredUsers = useMemo(() => {
    const q = query.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== "ALL" && u.role !== roleFilter) return false;
      if (statusFilter === "ACTIVE" && !u.is_active) return false;
      if (statusFilter === "INACTIVE" && u.is_active) return false;
      if (!q) return true;
      const deptText = u.department ? `${u.department.code} ${u.department.name}` : "";
      return (
        u.full_name.toLowerCase().includes(q) ||
        (u.job_title ?? "").toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        deptText.toLowerCase().includes(q)
      );
    });
  }, [users, query, roleFilter, statusFilter]);

  const managerCandidates = useMemo(
    () => users.filter((u) => u.role === "MANAGER" || u.role === "ADMIN"),
    [users],
  );

  const hasFilters = query.trim() !== "" || roleFilter !== "ALL" || statusFilter !== "ALL";

  function clearFilters() {
    setQuery("");
    setRoleFilter("ALL");
    setStatusFilter("ALL");
  }

  function openEdit(target: User) {
    setEditingUser(target);
    setEditFullName(target.full_name);
    setEditJobTitle(target.job_title ?? "");
    setEditRole(target.role);
    setEditDeptId(target.department_id ?? "");
    setEditManagerId(target.manager_id ?? "");
    setEditActive(target.is_active);
  }

  async function handleCreateSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmittingCreate(true);
    try {
      const created = await apiClient.createUser({
        full_name: newFullName.trim(),
        job_title: newJobTitle.trim() || null,
        email: newEmail.trim(),
        password: newPassword,
        role: newRole,
        department_id: newDeptId || null,
        manager_id: newManagerId || null,
        is_active: true,
      });
      toast.success("เพิ่มบุคลากรใหม่สำเร็จ", `${created.full_name} (${created.role})`);
      setCreateOpen(false);
      setNewFullName("");
      setNewJobTitle("");
      setNewEmail("");
      setNewPassword("");
      setNewRole("STAFF");
      setNewDeptId("");
      setNewManagerId("");
      await onChanged();
    } catch (err) {
      toast.error(
        "เพิ่มบุคลากรไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "กรุณาตรวจสอบข้อมูลและลองอีกครั้ง",
      );
    } finally {
      setSubmittingCreate(false);
    }
  }

  async function handleEditSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingUser) return;
    setSubmittingEdit(true);
    try {
      const updated = await apiClient.updateUser(editingUser.id, {
        full_name: editFullName.trim(),
        job_title: editJobTitle.trim() || null,
        role: editRole,
        department_id: editDeptId || null,
        manager_id: editManagerId || null,
        is_active: editActive,
      });
      toast.success("บันทึกข้อมูลบุคลากรแล้ว", `${updated.full_name} (${updated.role})`);
      setEditingUser(null);
      await onChanged();
    } catch (err) {
      toast.error(
        "บันทึกข้อมูลไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "กรุณาลองใหม่อีกครั้ง",
      );
    } finally {
      setSubmittingEdit(false);
    }
  }

  const isEditingSelf = editingUser?.id === currentUser.id;

  return (
    <div className="stack-lg">
      <section className="surface-card">
        <div className="section-bar">
          <div>
            <h2 className="card-title">รายชื่อบุคลากรในขอบเขตสิทธิ์ ({filteredUsers.length})</h2>
            <p className="card-subtitle">
              {isAdmin
                ? "Admin สามารถค้นหา เพิ่ม และแก้ไขสิทธิ์บุคลากรทุกคณะ/สำนักในมหาวิทยาลัย"
                : "ผู้บริหารสามารถตรวจสอบบุคลากรในคณะ/หน่วยงานและสายบังคับบัญชาภายใต้การดูแล"}
            </p>
          </div>
          {isAdmin && (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setCreateOpen(true)}
            >
              <Plus size={16} />
              <span>เพิ่มบุคลากรใหม่</span>
            </button>
          )}
        </div>

        <div className="table-toolbar">
          <div className="search-input-wrap">
            <Search size={16} className="search-icon" aria-hidden="true" />
            <input
              type="search"
              className="search-input"
              placeholder="ค้นหาชื่อ ตำแหน่ง อีเมล หรือคณะ/สำนัก..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="ค้นหาบุคลากร"
            />
          </div>

          <div className="toolbar-filters">
            <select
              className="select-input"
              aria-label="กรองตามบทบาท"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value as "ALL" | UserRole)}
            >
              <option value="ALL">ทุกบทบาท</option>
              <option value="ADMIN">ADMIN</option>
              <option value="MANAGER">MANAGER</option>
              <option value="STAFF">STAFF</option>
            </select>

            <select
              className="select-input"
              aria-label="กรองตามสถานะ"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as "ALL" | "ACTIVE" | "INACTIVE")}
            >
              <option value="ALL">ทุกสถานะ</option>
              <option value="ACTIVE">ใช้งานอยู่</option>
              <option value="INACTIVE">ระงับการใช้งาน</option>
            </select>

            {hasFilters && (
              <button type="button" className="btn btn-ghost" onClick={clearFilters}>
                <X size={15} />
                <span>ล้างตัวกรอง</span>
              </button>
            )}
          </div>
        </div>

        {isLoading ? (
          <TableSkeleton rows={4} columns={isAdmin ? 6 : 5} />
        ) : filteredUsers.length === 0 ? (
          <EmptyState
            icon={<UsersIcon size={24} />}
            title={hasFilters ? "ไม่พบผู้ใช้ที่ตรงกับเงื่อนไข" : "ยังไม่มีข้อมูลผู้ใช้"}
            description={
              hasFilters
                ? "ลองเปลี่ยนคำค้นหาหรือล้างตัวกรองสถานะเพื่อดูรายการทั้งหมด"
                : "เพิ่มบัญชีพนักงานคนแรกเพื่อเริ่มกำหนดสิทธิ์การเข้าถึง"
            }
            action={
              hasFilters ? (
                <button type="button" className="btn btn-secondary" onClick={clearFilters}>
                  ล้างตัวกรอง
                </button>
              ) : isAdmin ? (
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => setCreateOpen(true)}
                >
                  <UserPlus size={16} />
                  <span>เพิ่มผู้ใช้ใหม่</span>
                </button>
              ) : undefined
            }
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>บุคลากร</th>
                  <th>ตำแหน่งบริหาร / วิชาการ</th>
                  <th>บทบาท</th>
                  <th>คณะ / สำนัก / กอง</th>
                  <th>สถานะ</th>
                  <th>วันที่สร้าง</th>
                  {isAdmin && <th className="text-right">จัดการ</th>}
                </tr>
              </thead>
              <tbody>
                {filteredUsers.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <div className="user-cell">
                        <div className="avatar xs" aria-hidden="true">
                          {u.full_name.slice(0, 2).toUpperCase()}
                        </div>
                        <div>
                          <div className="cell-primary">
                            {u.full_name}
                            {u.id === currentUser.id && <span className="self-tag">คุณ</span>}
                          </div>
                          <div className="cell-secondary">{u.email}</div>
                        </div>
                      </div>
                    </td>
                    <td>
                      {u.job_title ? (
                        <span className="dept-text">{u.job_title}</span>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td>
                      <RoleBadge role={u.role} />
                    </td>
                    <td>
                      {u.department ? (
                        <span className="dept-text">
                          <strong>{u.department.code}</strong> · {u.department.name}
                        </span>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td>
                      <StatusBadge
                        label={u.is_active ? "ใช้งานอยู่" : "ระงับใช้งาน"}
                        tone={u.is_active ? "approved" : "rejected"}
                      />
                    </td>
                    <td className="muted nowrap">
                      {new Date(u.created_at).toLocaleDateString("th-TH", {
                        day: "2-digit",
                        month: "short",
                        year: "numeric",
                      })}
                    </td>
                    {isAdmin && (
                      <td className="text-right">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => openEdit(u)}
                        >
                          <Pencil size={14} />
                          <span>แก้ไข</span>
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Create User Drawer */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        variant="drawer"
        title="เพิ่มบุคลากรใหม่"
        subtitle="สร้างบัญชีมหาวิทยาลัยพร้อมกำหนดตำแหน่ง สิทธิ์ และคณะ/สำนักที่สังกัด"
      >
        <form id="create-user-form" className="form-stack" onSubmit={(e) => void handleCreateSubmit(e)}>
          <label className="field">
            <span>ชื่อ-นามสกุล (รวมตำแหน่งทางวิชาการถ้ามี)</span>
            <input
              type="text"
              required
              placeholder="เช่น อ.ดร.สมหญิง วิชาการ"
              value={newFullName}
              onChange={(e) => setNewFullName(e.target.value)}
            />
          </label>

          <label className="field">
            <span>ตำแหน่งบริหาร / วิชาการ</span>
            <input
              type="text"
              maxLength={150}
              placeholder="เช่น อาจารย์ประจำภาควิชา, หัวหน้าภาควิชา, คณบดี"
              value={newJobTitle}
              onChange={(e) => setNewJobTitle(e.target.value)}
            />
          </label>

          <label className="field">
            <span>อีเมลมหาวิทยาลัย</span>
            <input
              type="email"
              required
              placeholder="name@eoffice.local"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
            />
          </label>

          <label className="field">
            <span>รหัสผ่านเริ่มต้น</span>
            <input
              type="password"
              required
              minLength={8}
              placeholder="อย่างน้อย 8 ตัวอักษร"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
          </label>

          <div className="form-grid-2">
            <label className="field">
              <span>บทบาท (Role)</span>
              <select value={newRole} onChange={(e) => setNewRole(e.target.value as UserRole)}>
                <option value="STAFF">STAFF</option>
                <option value="MANAGER">MANAGER</option>
                <option value="ADMIN">ADMIN</option>
              </select>
            </label>

            <label className="field">
              <span>คณะ / สำนัก / กอง</span>
              <select value={newDeptId} onChange={(e) => setNewDeptId(e.target.value)}>
                <option value="">— ไม่ระบุหน่วยงาน —</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="field">
            <span>ผู้บังคับบัญชา (หัวหน้าภาค / คณบดี)</span>
            <select value={newManagerId} onChange={(e) => setNewManagerId(e.target.value)}>
              <option value="">— ไม่ระบุ —</option>
              {managerCandidates.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                  {m.job_title ? ` (${m.job_title})` : ` (${m.role})`}
                </option>
              ))}
            </select>
          </label>

          <div className="drawer-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setCreateOpen(false)}
            >
              ยกเลิก
            </button>
            <button type="submit" className="btn btn-primary" disabled={submittingCreate}>
              {submittingCreate ? "กำลังบันทึก..." : "สร้างบัญชีบุคลากร"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit User Drawer */}
      <Modal
        open={editingUser !== null}
        onClose={() => setEditingUser(null)}
        variant="drawer"
        title="แก้ไขข้อมูลบุคลากร"
        subtitle={editingUser ? editingUser.email : undefined}
      >
        <form className="form-stack" onSubmit={(e) => void handleEditSubmit(e)}>
          <label className="field">
            <span>ชื่อ-นามสกุล</span>
            <input
              type="text"
              required
              value={editFullName}
              onChange={(e) => setEditFullName(e.target.value)}
            />
          </label>

          <label className="field">
            <span>ตำแหน่งบริหาร / วิชาการ</span>
            <input
              type="text"
              maxLength={150}
              placeholder="เช่น คณบดีคณะวิศวกรรมศาสตร์"
              value={editJobTitle}
              onChange={(e) => setEditJobTitle(e.target.value)}
            />
          </label>

          <div className="form-grid-2">
            <label className="field">
              <span>บทบาท (Role)</span>
              <select
                value={editRole}
                disabled={isEditingSelf}
                onChange={(e) => setEditRole(e.target.value as UserRole)}
              >
                <option value="STAFF">STAFF</option>
                <option value="MANAGER">MANAGER</option>
                <option value="ADMIN">ADMIN</option>
              </select>
            </label>

            <label className="field">
              <span>คณะ / สำนัก / กอง</span>
              <select value={editDeptId} onChange={(e) => setEditDeptId(e.target.value)}>
                <option value="">— ไม่ระบุหน่วยงาน —</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="field">
            <span>ผู้บังคับบัญชา (หัวหน้าภาค / คณบดี)</span>
            <select value={editManagerId} onChange={(e) => setEditManagerId(e.target.value)}>
              <option value="">— ไม่ระบุ —</option>
              {managerCandidates
                .filter((m) => m.id !== editingUser?.id)
                .map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name}
                    {m.job_title ? ` (${m.job_title})` : ` (${m.role})`}
                  </option>
                ))}
            </select>
          </label>

          <label className="toggle-field">
            <input
              type="checkbox"
              checked={editActive}
              disabled={isEditingSelf}
              onChange={(e) => setEditActive(e.target.checked)}
            />
            <div>
              <div className="toggle-label">เปิดใช้งานบัญชีนี้ (Active)</div>
              <div className="toggle-hint">
                {isEditingSelf
                  ? "ระบบป้องกันไม่ให้ Admin ลดสิทธิ์หรือปิดบัญชีของตัวเอง"
                  : "หากปิดใช้งาน ผู้ใช้จะไม่สามารถเข้าสู่ระบบได้"}
              </div>
            </div>
          </label>

          <div className="drawer-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setEditingUser(null)}
            >
              ยกเลิก
            </button>
            <button type="submit" className="btn btn-primary" disabled={submittingEdit}>
              {submittingEdit ? "กำลังบันทึก..." : "บันทึกการเปลี่ยนแปลง"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
