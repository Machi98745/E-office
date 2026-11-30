import { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Eye, Search, ShieldCheck, X } from "lucide-react";

import { apiClient, type AuditLogItem } from "../../api/client";
import { EmptyState } from "../ui/EmptyState";
import { Modal } from "../ui/Modal";
import { TableSkeleton } from "../ui/Skeleton";
import { getAuditActionTone, StatusBadge } from "../ui/StatusBadge";
import { useToast } from "../ui/ToastProvider";

const PAGE_SIZE = 15;

const ACTION_OPTIONS = [
  "AUTH_LOGIN",
  "AUTH_LOGIN_FAILED",
  "AUTH_REGISTER",
  "AUTH_LOGOUT",
  "USER_CREATED",
  "USER_UPDATED",
  "DEPARTMENT_CREATED",
  "FILE_UPLOADED",
  "DOC_CREATED",
  "DOC_UPDATED",
  "DOC_SENT",
  "DOC_RECIPIENT_ACTION",
  "DOC_STATUS_UPDATED",
  "DOC_ENDORSED",
  "DOC_APPROVED",
  "DOC_REJECTED",
  "DOC_RETURNED",
  "LEAVE_CREATED",
  "LEAVE_APPROVED",
  "LEAVE_REJECTED",
  "LEAVE_CANCELLED",
  "ROOM_CREATED",
  "ROOM_UPDATED",
  "BOOKING_CREATED",
  "BOOKING_CANCELLED",
  "SYSTEM_SEEDED",
];

const ENTITY_OPTIONS = [
  "user",
  "department",
  "file",
  "document",
  "leave_request",
  "meeting_room",
  "room_booking",
  "system",
];

interface AuditLogsSectionProps {
  refreshSignal: number;
}

export function AuditLogsSection({ refreshSignal }: AuditLogsSectionProps) {
  const toast = useToast();
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [actionFilter, setActionFilter] = useState("");
  const [entityFilter, setEntityFilter] = useState("");
  const [searchText, setSearchText] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedLog, setSelectedLog] = useState<AuditLogItem | null>(null);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.getAuditLogs({
        limit: PAGE_SIZE,
        offset,
        action: actionFilter || undefined,
        entity_type: entityFilter || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      toast.error(
        "โหลดประวัติการทำงานไม่สำเร็จ",
        err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
      );
    } finally {
      setLoading(false);
    }
  }, [offset, actionFilter, entityFilter, toast]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs, refreshSignal]);

  const visibleItems = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (log) =>
        log.action.toLowerCase().includes(q) ||
        log.entity_type.toLowerCase().includes(q) ||
        (log.actor_name ?? "").toLowerCase().includes(q) ||
        (log.actor_email ?? "").toLowerCase().includes(q) ||
        (log.ip_address ?? "").toLowerCase().includes(q) ||
        JSON.stringify(log.new_values ?? "").toLowerCase().includes(q),
    );
  }, [items, searchText]);

  const hasFilters = Boolean(actionFilter || entityFilter || searchText.trim());
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  function clearFilters() {
    setActionFilter("");
    setEntityFilter("");
    setSearchText("");
    setOffset(0);
  }

  return (
    <div className="stack-lg">
      <section className="surface-card">
        <div className="section-bar">
          <div>
            <h2 className="card-title">บันทึกกิจกรรมระบบ (Audit Logs)</h2>
            <p className="card-subtitle">
              พบทั้งหมด {total} รายการ • บันทึกทุกการสร้าง แก้ไข อนุมัติ และยกเลิกจากฐานข้อมูลจริง
            </p>
          </div>
        </div>

        <div className="table-toolbar">
          <div className="search-input-wrap">
            <Search size={16} className="search-icon" aria-hidden="true" />
            <input
              type="search"
              className="search-input"
              placeholder="ค้นหาชื่อผู้ทำรายการ, Action, IP หรือรายละเอียด..."
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              aria-label="ค้นหา Audit Log"
            />
          </div>

          <div className="toolbar-filters">
            <select
              className="select-input"
              aria-label="กรองตาม Action"
              value={actionFilter}
              onChange={(e) => {
                setActionFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">ทุก Action</option>
              {ACTION_OPTIONS.map((act) => (
                <option key={act} value={act}>
                  {act}
                </option>
              ))}
            </select>

            <select
              className="select-input"
              aria-label="กรองตาม Entity"
              value={entityFilter}
              onChange={(e) => {
                setEntityFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">ทุก Entity</option>
              {ENTITY_OPTIONS.map((ent) => (
                <option key={ent} value={ent}>
                  {ent}
                </option>
              ))}
            </select>

            {hasFilters && (
              <button type="button" className="btn btn-ghost" onClick={clearFilters}>
                <X size={15} />
                <span>ล้างตัวกรอง</span>
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <TableSkeleton rows={6} columns={6} />
        ) : visibleItems.length === 0 ? (
          <EmptyState
            icon={<ShieldCheck size={24} />}
            title="ไม่พบรายการ Audit Log"
            description="ไม่มีบันทึกกิจกรรมที่ตรงกับเงื่อนไขการค้นหาในหน้านี้"
            action={
              hasFilters ? (
                <button type="button" className="btn btn-secondary" onClick={clearFilters}>
                  ล้างตัวกรอง
                </button>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>วัน-เวลา</th>
                    <th>ผู้ทำรายการ</th>
                    <th>Action</th>
                    <th>Entity</th>
                    <th>IP Address</th>
                    <th className="text-right">รายละเอียด</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleItems.map((log) => (
                    <tr key={log.id} className="clickable-row" onClick={() => setSelectedLog(log)}>
                      <td className="nowrap">
                        {new Date(log.created_at).toLocaleString("th-TH", {
                          dateStyle: "short",
                          timeStyle: "medium",
                        })}
                      </td>
                      <td>
                        <div className="cell-primary">{log.actor_name ?? "ระบบ"}</div>
                        {log.actor_email && <div className="cell-secondary">{log.actor_email}</div>}
                      </td>
                      <td>
                        <StatusBadge label={log.action} tone={getAuditActionTone(log.action)} />
                      </td>
                      <td>
                        <code className="code-pill">{log.entity_type}</code>
                      </td>
                      <td className="muted nowrap">{log.ip_address ?? "—"}</td>
                      <td className="text-right">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedLog(log);
                          }}
                        >
                          <Eye size={14} />
                          <span>ดูข้อมูล</span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="pagination-bar">
              <span className="muted">
                หน้า {currentPage} จาก {totalPages} ({total} รายการ)
              </span>
              <div className="pagination-actions">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={offset === 0}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                >
                  <ChevronLeft size={15} />
                  <span>ก่อนหน้า</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={offset + PAGE_SIZE >= total}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                >
                  <span>ถัดไป</span>
                  <ChevronRight size={15} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      <Modal
        open={selectedLog !== null}
        onClose={() => setSelectedLog(null)}
        variant="drawer"
        title="รายละเอียด Audit Log"
        subtitle={
          selectedLog
            ? `${selectedLog.action} • ${new Date(selectedLog.created_at).toLocaleString("th-TH")}`
            : undefined
        }
      >
        {selectedLog && (
          <div className="detail-stack">
            <div className="detail-row">
              <span>ผู้ทำรายการ</span>
              <span>
                {selectedLog.actor_name
                  ? `${selectedLog.actor_name} (${selectedLog.actor_email ?? ""})`
                  : "ระบบ"}
              </span>
            </div>
            <div className="detail-row">
              <span>Action</span>
              <StatusBadge
                label={selectedLog.action}
                tone={getAuditActionTone(selectedLog.action)}
              />
            </div>
            <div className="detail-row">
              <span>Entity Type</span>
              <code className="code-pill">{selectedLog.entity_type}</code>
            </div>
            <div className="detail-row">
              <span>Entity ID</span>
              <code className="code-text">{selectedLog.entity_id ?? "—"}</code>
            </div>
            <div className="detail-row">
              <span>IP Address</span>
              <span>{selectedLog.ip_address ?? "—"}</span>
            </div>
            <div className="detail-block">
              <div className="detail-block-label">User Agent</div>
              <div className="detail-code-box">{selectedLog.user_agent ?? "—"}</div>
            </div>
            {selectedLog.old_values && (
              <div className="detail-block">
                <div className="detail-block-label">ค่าเดิม (old_values)</div>
                <pre className="detail-code-box">
                  {JSON.stringify(selectedLog.old_values, null, 2)}
                </pre>
              </div>
            )}
            {selectedLog.new_values && (
              <div className="detail-block">
                <div className="detail-block-label">ค่าใหม่ (new_values)</div>
                <pre className="detail-code-box">
                  {JSON.stringify(selectedLog.new_values, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
