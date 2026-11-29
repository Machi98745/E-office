import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  Check,
  Plus,
  X,
  XCircle,
} from "lucide-react";

import {
  apiClient,
  ApiError,
  type LeaveBalanceItem,
  type LeaveRequestItem,
  type LeaveStatus,
  type LeaveType,
} from "../api/client";
import { Layout } from "../components/Layout";
import { EmptyState } from "../components/ui/EmptyState";
import { Modal } from "../components/ui/Modal";
import { KpiSkeleton, TableSkeleton } from "../components/ui/Skeleton";
import { StatusBadge, type BadgeTone } from "../components/ui/StatusBadge";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

const LEAVE_STATUS_META: Record<LeaveStatus, { label: string; tone: BadgeTone }> = {
  PENDING: { label: "รออนุมัติ (Pending)", tone: "pending" },
  APPROVED: { label: "อนุมัติแล้ว (Approved)", tone: "approved" },
  REJECTED: { label: "ปฏิเสธ (Rejected)", tone: "rejected" },
  CANCELLED: { label: "ยกเลิกแล้ว", tone: "neutral" },
};

function calcDays(start: string, end: string): number {
  if (!start || !end) return 0;
  const s = new Date(`${start}T00:00:00`);
  const e = new Date(`${end}T00:00:00`);
  const diff = Math.round((e.getTime() - s.getTime()) / (1000 * 60 * 60 * 24)) + 1;
  return diff > 0 ? diff : 0;
}

export function LeavesPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [leaveTypes, setLeaveTypes] = useState<LeaveType[]>([]);
  const [balances, setBalances] = useState<LeaveBalanceItem[]>([]);
  const [leaves, setLeaves] = useState<LeaveRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  // Filters
  const [statusFilter, setStatusFilter] = useState<LeaveStatus | "">("");
  const [scopeFilter, setScopeFilter] = useState<"all" | "mine">("all");

  // Create Leave Drawer
  const [createOpen, setCreateOpen] = useState(false);
  const [leaveTypeId, setLeaveTypeId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [reason, setReason] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Decision Modal (Approve / Reject)
  const [decidingLeave, setDecidingLeave] = useState<LeaveRequestItem | null>(null);
  const [decisionType, setDecisionType] = useState<"APPROVED" | "REJECTED">("APPROVED");
  const [decisionComment, setDecisionComment] = useState("");
  const [deciding, setDeciding] = useState(false);

  const loadData = useCallback(
    async (manual = false) => {
      if (manual) setRefreshing(true);
      try {
        const [typesRes, balRes, leavesRes] = await Promise.all([
          apiClient.getLeaveTypes(),
          apiClient.getLeaveBalances(),
          apiClient.getLeaves({
            status: statusFilter,
            scope: user?.role === "STAFF" ? "mine" : scopeFilter,
          }),
        ]);
        setLeaveTypes(typesRes);
        setBalances(balRes);
        setLeaves(leavesRes);
        if (!leaveTypeId && typesRes.length > 0) {
          setLeaveTypeId(typesRes[0].id);
        }
        if (manual) toast.success("อัปเดตข้อมูลใบลาแล้ว");
      } catch (err) {
        toast.error(
          "โหลดข้อมูลใบลาไม่สำเร็จ",
          err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [statusFilter, scopeFilter, user?.role, leaveTypeId, toast],
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  const previewDays = useMemo(() => calcDays(startDate, endDate), [startDate, endDate]);

  async function handleCreateLeave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!leaveTypeId) {
      setFormError("กรุณาเลือกประเภทการลา");
      return;
    }
    if (previewDays <= 0) {
      setFormError("วันสิ้นสุดต้องไม่น้อยกว่าวันเริ่มต้น");
      return;
    }
    setSubmitting(true);
    try {
      await apiClient.createLeave({
        leave_type_id: leaveTypeId,
        start_date: startDate,
        end_date: endDate,
        reason: reason.trim(),
      });
      toast.success("ยื่นคำขอลาเรียบร้อยแล้ว", `จำนวน ${previewDays} วัน (สถานะรออนุมัติ)`);
      setCreateOpen(false);
      setStartDate("");
      setEndDate("");
      setReason("");
      await loadData(false);
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : "ไม่สามารถยื่นใบลาได้";
      setFormError(msg);
      toast.error("ยื่นใบลาไม่สำเร็จ", msg);
    } finally {
      setSubmitting(false);
    }
  }

  function openDecision(leave: LeaveRequestItem, decision: "APPROVED" | "REJECTED") {
    setDecidingLeave(leave);
    setDecisionType(decision);
    setDecisionComment("");
  }

  async function handleDecisionSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!decidingLeave) return;
    setDeciding(true);
    try {
      await apiClient.decideLeave(decidingLeave.id, {
        decision: decisionType,
        comment: decisionComment.trim() || undefined,
      });
      toast.success(
        decisionType === "APPROVED" ? "อนุมัติใบลาเรียบร้อยแล้ว" : "ปฏิเสธใบลาเรียบร้อยแล้ว",
        `${decidingLeave.employee?.full_name ?? "พนักงาน"} (${decidingLeave.total_days} วัน)`,
      );
      setDecidingLeave(null);
      await loadData(false);
    } catch (err) {
      toast.error(
        "ดำเนินการไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "กรุณาลองใหม่อีกครั้ง",
      );
    } finally {
      setDeciding(false);
    }
  }

  async function handleCancelLeave(leave: LeaveRequestItem) {
    try {
      await apiClient.cancelLeave(leave.id);
      toast.info("ยกเลิกใบลาเรียบร้อยแล้ว");
      await loadData(false);
    } catch (err) {
      toast.error("ยกเลิกใบลาไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    }
  }

  function canDecide(leave: LeaveRequestItem): boolean {
    if (!user || leave.status !== "PENDING") return false;
    if (user.role === "ADMIN") return true;
    if (user.role === "MANAGER") return leave.employee_id !== user.id;
    return false;
  }

  function canCancel(leave: LeaveRequestItem): boolean {
    if (!user || leave.status !== "PENDING") return false;
    return leave.employee_id === user.id || user.role === "ADMIN";
  }

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <div className="stack-lg">
        {/* Leave Balances KPI */}
        {loading ? (
          <KpiSkeleton count={3} />
        ) : (
          <section className="kpi-grid cols-3" aria-label="สิทธิ์วันลาคงเหลือประจำปี">
            {balances.map((b) => (
              <article key={b.leave_type.id} className="surface-card kpi-card">
                <div className="kpi-top">
                  <span className="kpi-label">
                    {b.leave_type.name} ({b.leave_type.code})
                  </span>
                  <StatusBadge
                    label={`คงเหลือ ${b.remaining_days} วัน`}
                    tone={b.remaining_days > 0 ? "approved" : "rejected"}
                  />
                </div>
                <div className="kpi-value">
                  {b.remaining_days}{" "}
                  <span className="kpi-unit">/ {b.max_days_per_year} วัน</span>
                </div>
                <div className="kpi-foot">
                  ใช้ไปแล้ว {b.used_days} วัน • รออนุมัติ {b.pending_days} วัน
                </div>
              </article>
            ))}
          </section>
        )}

        {/* Leaves Table */}
        <section className="surface-card">
          <div className="section-bar">
            <div>
              <h2 className="card-title">รายการคำขอลา ({leaves.length})</h2>
              <p className="card-subtitle">
                {user?.role === "STAFF"
                  ? "แสดงประวัติการยื่นใบลาของคุณทั้งหมด"
                  : "ตรวจสอบและอนุมัติคำขอลาของพนักงานในขอบเขตสิทธิ์"}
              </p>
            </div>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                setFormError(null);
                setCreateOpen(true);
              }}
            >
              <Plus size={16} />
              <span>ยื่นใบลาใหม่</span>
            </button>
          </div>

          <div className="table-toolbar">
            <div className="toolbar-filters">
              {user && user.role !== "STAFF" && (
                <div className="segmented-inline" role="tablist">
                  <button
                    type="button"
                    className={`seg-btn ${scopeFilter === "all" ? "active" : ""}`}
                    onClick={() => setScopeFilter("all")}
                  >
                    {user.role === "ADMIN" ? "ทั้งหมดในองค์กร" : "ทีมและแผนกของฉัน"}
                  </button>
                  <button
                    type="button"
                    className={`seg-btn ${scopeFilter === "mine" ? "active" : ""}`}
                    onClick={() => setScopeFilter("mine")}
                  >
                    เฉพาะใบลาของฉัน
                  </button>
                </div>
              )}

              <select
                className="select-input"
                aria-label="กรองตามสถานะใบลา"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as LeaveStatus | "")}
              >
                <option value="">ทุกสถานะ</option>
                <option value="PENDING">รออนุมัติ (Pending)</option>
                <option value="APPROVED">อนุมัติแล้ว (Approved)</option>
                <option value="REJECTED">ปฏิเสธ (Rejected)</option>
                <option value="CANCELLED">ยกเลิกแล้ว</option>
              </select>

              {statusFilter && (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => setStatusFilter("")}
                >
                  <X size={15} />
                  <span>ล้างตัวกรอง</span>
                </button>
              )}
            </div>
          </div>

          {loading ? (
            <TableSkeleton rows={4} columns={6} />
          ) : leaves.length === 0 ? (
            <EmptyState
              icon={<CalendarClock size={24} />}
              title="ไม่พบรายการใบลา"
              description={
                statusFilter
                  ? "ไม่มีใบลาในสถานะที่เลือก"
                  : "เริ่มต้นยื่นคำขอลาออนไลน์ได้ทันทีผ่านปุ่มด้านบน"
              }
              action={
                statusFilter ? (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setStatusFilter("")}
                  >
                    แสดงทุกสถานะ
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => setCreateOpen(true)}
                  >
                    <Plus size={16} />
                    <span>ยื่นใบลาใหม่</span>
                  </button>
                )
              }
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ผู้ยื่นลา</th>
                    <th>ประเภท</th>
                    <th>ช่วงวันที่</th>
                    <th>จำนวนวัน</th>
                    <th>เหตุผล / ความเห็นผู้อนุมัติ</th>
                    <th>สถานะ</th>
                    <th className="text-right">จัดการ</th>
                  </tr>
                </thead>
                <tbody>
                  {leaves.map((leave) => {
                    const meta = LEAVE_STATUS_META[leave.status];
                    return (
                      <tr key={leave.id}>
                        <td>
                          <div className="cell-primary">{leave.employee?.full_name ?? "—"}</div>
                          <div className="cell-secondary">
                            {leave.employee?.department?.code ?? leave.employee?.email ?? ""}
                          </div>
                        </td>
                        <td className="nowrap">
                          <span className="dept-chip">{leave.leave_type?.name ?? "—"}</span>
                        </td>
                        <td className="nowrap">
                          {leave.start_date} → {leave.end_date}
                        </td>
                        <td className="nowrap">
                          <strong>{leave.total_days}</strong> วัน
                        </td>
                        <td>
                          <div className="cell-primary">{leave.reason}</div>
                          {leave.approver_comment && (
                            <div className="cell-secondary">
                              ผู้อนุมัติ ({leave.approver?.full_name ?? "—"}): {leave.approver_comment}
                            </div>
                          )}
                        </td>
                        <td>
                          <StatusBadge label={meta.label} tone={meta.tone} />
                        </td>
                        <td className="text-right nowrap">
                          <div className="inline-group end">
                            {canDecide(leave) && (
                              <>
                                <button
                                  type="button"
                                  className="btn btn-approve btn-sm"
                                  onClick={() => openDecision(leave, "APPROVED")}
                                >
                                  <Check size={14} />
                                  <span>อนุมัติ</span>
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-reject btn-sm"
                                  onClick={() => openDecision(leave, "REJECTED")}
                                >
                                  <XCircle size={14} />
                                  <span>ปฏิเสธ</span>
                                </button>
                              </>
                            )}
                            {canCancel(leave) && (
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                onClick={() => void handleCancelLeave(leave)}
                              >
                                ยกเลิก
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Submit Leave Drawer */}
        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          variant="drawer"
          title="ยื่นคำขอลาออนไลน์"
          subtitle="ระบบจะตรวจสอบวันลาซ้อนและสิทธิ์วันลาคงเหลือให้อัตโนมัติ"
        >
          <form className="form-stack" onSubmit={(e) => void handleCreateLeave(e)}>
            {formError && (
              <div className="alert-banner error" role="alert">
                <AlertCircle size={16} />
                <span>{formError}</span>
              </div>
            )}

            <label className="field">
              <span>ประเภทการลา</span>
              <select
                required
                value={leaveTypeId}
                onChange={(e) => setLeaveTypeId(e.target.value)}
              >
                {leaveTypes.map((lt) => (
                  <option key={lt.id} value={lt.id}>
                    {lt.name} ({lt.code}) — สูงสุด {lt.max_days_per_year} วัน/ปี
                  </option>
                ))}
              </select>
            </label>

            <div className="form-grid-2">
              <label className="field">
                <span>วันที่เริ่มต้น</span>
                <input
                  type="date"
                  required
                  value={startDate}
                  onChange={(e) => {
                    setStartDate(e.target.value);
                    if (!endDate || e.target.value > endDate) {
                      setEndDate(e.target.value);
                    }
                  }}
                />
              </label>

              <label className="field">
                <span>วันที่สิ้นสุด</span>
                <input
                  type="date"
                  required
                  min={startDate || undefined}
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                />
              </label>
            </div>

            {previewDays > 0 && (
              <div className="info-pill">
                คำนวณจำนวนวันลาอัตโนมัติ: <strong>{previewDays} วัน</strong>
              </div>
            )}

            <label className="field">
              <span>เหตุผลการลา</span>
              <textarea
                className="textarea-input"
                required
                rows={3}
                placeholder="ระบุเหตุผลการลาและรายละเอียดผู้รับผิดชอบงานแทน (ถ้ามี)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setCreateOpen(false)}
              >
                ยกเลิก
              </button>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? "กำลังส่งคำขอ..." : "ส่งคำขอลา"}
              </button>
            </div>
          </form>
        </Modal>

        {/* Approve / Reject Modal */}
        <Modal
          open={decidingLeave !== null}
          onClose={() => setDecidingLeave(null)}
          variant="modal"
          title={decisionType === "APPROVED" ? "ยืนยันการอนุมัติใบลา" : "ยืนยันการปฏิเสธใบลา"}
          subtitle={
            decidingLeave
              ? `${decidingLeave.employee?.full_name ?? ""} • ${decidingLeave.start_date} ถึง ${decidingLeave.end_date} (${decidingLeave.total_days} วัน)`
              : undefined
          }
        >
          <form className="form-stack" onSubmit={(e) => void handleDecisionSubmit(e)}>
            <label className="field">
              <span>ความเห็นผู้อนุมัติ (ไม่บังคับ)</span>
              <textarea
                className="textarea-input"
                rows={3}
                placeholder={
                  decisionType === "APPROVED"
                    ? "เช่น อนุมัติเรียบร้อย พักผ่อนให้เต็มที่"
                    : "ระบุเหตุผลที่ไม่อนุมัติ..."
                }
                value={decisionComment}
                onChange={(e) => setDecisionComment(e.target.value)}
              />
            </label>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setDecidingLeave(null)}
              >
                ยกเลิก
              </button>
              <button
                type="submit"
                className={`btn ${decisionType === "APPROVED" ? "btn-approve" : "btn-reject"}`}
                disabled={deciding}
              >
                {deciding
                  ? "กำลังบันทึก..."
                  : decisionType === "APPROVED"
                    ? "ยืนยันอนุมัติ"
                    : "ยืนยันปฏิเสธ"}
              </button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
