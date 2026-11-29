import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Eye,
  FileText,
  Forward,
  Plus,
  Search,
  Send,
  X,
} from "lucide-react";

import {
  apiClient,
  ApiError,
  type Department,
  type DocumentItem,
  type DocumentPriority,
  type DocumentStatus,
  type DocumentType,
  type UserDirectoryItem,
} from "../api/client";
import { Layout } from "../components/Layout";
import { EmptyState } from "../components/ui/EmptyState";
import { Modal } from "../components/ui/Modal";
import { TableSkeleton } from "../components/ui/Skeleton";
import { StatusBadge, type BadgeTone } from "../components/ui/StatusBadge";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

const DOC_TYPE_LABELS: Record<DocumentType, string> = {
  INCOMING: "รับเข้า (IN)",
  OUTGOING: "ส่งออก (OUT)",
  INTERNAL: "ภายใน (INT)",
};

const DOC_STATUS_META: Record<DocumentStatus, { label: string; tone: BadgeTone }> = {
  DRAFT: { label: "ฉบับร่าง", tone: "neutral" },
  SENT: { label: "ส่งแล้ว", tone: "pending" },
  RECEIVED: { label: "รับเรื่องแล้ว", tone: "accent" },
  COMPLETED: { label: "เสร็จสิ้น", tone: "approved" },
  ARCHIVED: { label: "จัดเก็บแล้ว", tone: "neutral" },
};

const PRIORITY_META: Record<DocumentPriority, { label: string; tone: BadgeTone }> = {
  NORMAL: { label: "ปกติ", tone: "neutral" },
  URGENT: { label: "ด่วน", tone: "pending" },
  CRITICAL: { label: "ด่วนที่สุด", tone: "rejected" },
};

const RECIPIENT_META = {
  PENDING: { label: "รอรับทราบ", tone: "pending" as BadgeTone },
  READ: { label: "อ่านแล้ว", tone: "accent" as BadgeTone },
  ACKNOWLEDGED: { label: "รับทราบแล้ว", tone: "approved" as BadgeTone },
  FORWARDED: { label: "ส่งต่อแล้ว", tone: "neutral" as BadgeTone },
};

export function DocumentsPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [directory, setDirectory] = useState<UserDirectoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  // Filters
  const [q, setQ] = useState("");
  const [typeFilter, setTypeFilter] = useState<DocumentType | "">("");
  const [statusFilter, setStatusFilter] = useState<DocumentStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<DocumentPriority | "">("");

  // Create Drawer
  const [createOpen, setCreateOpen] = useState(false);
  const [docType, setDocType] = useState<DocumentType>("INTERNAL");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<DocumentPriority>("NORMAL");
  const [initialStatus, setInitialStatus] = useState<"DRAFT" | "SENT">("SENT");
  const [toDeptId, setToDeptId] = useState("");
  const [externalOrg, setExternalOrg] = useState("");
  const [selectedRecipients, setSelectedRecipients] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  // Detail Drawer
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [actionNote, setActionNote] = useState("");
  const [forwardUserId, setForwardUserId] = useState("");
  const [busyAction, setBusyAction] = useState(false);

  const loadData = useCallback(
    async (manual = false) => {
      if (manual) setRefreshing(true);
      try {
        const [docsRes, deptRes, dirRes] = await Promise.all([
          apiClient.getDocuments({
            doc_type: typeFilter,
            status: statusFilter,
            priority: priorityFilter,
            q,
          }),
          apiClient.getDepartments(),
          apiClient.getUserDirectory(),
        ]);
        setDocuments(docsRes);
        setDepartments(deptRes);
        setDirectory(dirRes);
        if (manual) toast.success("อัปเดตรายการเอกสารแล้ว");
      } catch (err) {
        toast.error(
          "โหลดรายการเอกสารไม่สำเร็จ",
          err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [typeFilter, statusFilter, priorityFilter, q, toast],
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  function toggleRecipient(uid: string) {
    setSelectedRecipients((prev) =>
      prev.includes(uid) ? prev.filter((id) => id !== uid) : [...prev, uid],
    );
  }

  async function handleCreateDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const created = await apiClient.createDocument({
        doc_type: docType,
        title: title.trim(),
        description: description.trim() || null,
        priority,
        status: initialStatus,
        to_department_id: toDeptId || null,
        external_org: externalOrg.trim() || null,
        recipient_user_ids: selectedRecipients,
      });
      toast.success("ออกเลขที่เอกสารสำเร็จ", `${created.doc_number} — ${created.title}`);
      setCreateOpen(false);
      setTitle("");
      setDescription("");
      setExternalOrg("");
      setToDeptId("");
      setSelectedRecipients([]);
      setPriority("NORMAL");
      setInitialStatus("SENT");
      await loadData(false);
    } catch (err) {
      toast.error(
        "สร้างเอกสารไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "กรุณาตรวจสอบข้อมูลอีกครั้ง",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSendDraft(doc: DocumentItem) {
    setBusyAction(true);
    try {
      const updated = await apiClient.sendDocument(doc.id);
      setSelectedDoc(updated);
      toast.success("ส่งเอกสารเรียบร้อยแล้ว", updated.doc_number);
      await loadData(false);
    } catch (err) {
      toast.error("ส่งเอกสารไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleRecipientAction(
    doc: DocumentItem,
    action: "READ" | "ACKNOWLEDGED" | "FORWARDED",
  ) {
    if (action === "FORWARDED" && !forwardUserId) {
      toast.error("กรุณาเลือกผู้รับปลายทางที่จะส่งต่อ");
      return;
    }
    setBusyAction(true);
    try {
      const updated = await apiClient.documentRecipientAction(doc.id, {
        action,
        note: actionNote.trim() || undefined,
        forward_to_user_ids: action === "FORWARDED" && forwardUserId ? [forwardUserId] : [],
      });
      setSelectedDoc(updated);
      setActionNote("");
      setForwardUserId("");
      toast.success("บันทึกสถานะผู้รับแล้ว", `${doc.doc_number} (${RECIPIENT_META[action].label})`);
      await loadData(false);
    } catch (err) {
      toast.error("อัปเดตสถานะไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleChangeDocStatus(
    doc: DocumentItem,
    nextStatus: "SENT" | "RECEIVED" | "COMPLETED" | "ARCHIVED",
  ) {
    setBusyAction(true);
    try {
      const updated = await apiClient.updateDocumentStatus(doc.id, nextStatus);
      setSelectedDoc(updated);
      toast.success("เปลี่ยนสถานะเอกสารแล้ว", `${doc.doc_number} → ${DOC_STATUS_META[nextStatus].label}`);
      await loadData(false);
    } catch (err) {
      toast.error("เปลี่ยนสถานะไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    } finally {
      setBusyAction(false);
    }
  }

  const hasFilters = Boolean(q.trim() || typeFilter || statusFilter || priorityFilter);

  function clearFilters() {
    setQ("");
    setTypeFilter("");
    setStatusFilter("");
    setPriorityFilter("");
  }

  const canActAsRecipient = (doc: DocumentItem) => {
    if (!user) return false;
    if (user.role === "ADMIN" || user.role === "MANAGER") return true;
    return doc.recipients.some((r) => r.recipient_user_id === user.id);
  };

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <div className="stack-lg">
        <section className="surface-card">
          <div className="section-bar">
            <div>
              <h2 className="card-title">ทะเบียนรับ-ส่งเอกสาร ({documents.length})</h2>
              <p className="card-subtitle">
                สร้างเอกสารพร้อมออกเลขที่อัตโนมัติ (IN / OUT / INT) ส่งต่อ และติดตามสถานะผู้รับ
              </p>
            </div>
            <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
              <Plus size={16} />
              <span>สร้างเอกสารใหม่</span>
            </button>
          </div>

          <div className="table-toolbar">
            <div className="search-input-wrap">
              <Search size={16} className="search-icon" aria-hidden="true" />
              <input
                type="search"
                className="search-input"
                placeholder="ค้นหาเลขที่เอกสาร หัวข้อ หรือหน่วยงาน..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
                aria-label="ค้นหาเอกสาร"
              />
            </div>

            <div className="toolbar-filters">
              <select
                className="select-input"
                aria-label="กรองตามประเภทเอกสาร"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value as DocumentType | "")}
              >
                <option value="">ทุกประเภท</option>
                <option value="INCOMING">รับเข้า (IN)</option>
                <option value="OUTGOING">ส่งออก (OUT)</option>
                <option value="INTERNAL">ภายใน (INT)</option>
              </select>

              <select
                className="select-input"
                aria-label="กรองตามสถานะเอกสาร"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as DocumentStatus | "")}
              >
                <option value="">ทุกสถานะ</option>
                <option value="DRAFT">ฉบับร่าง</option>
                <option value="SENT">ส่งแล้ว</option>
                <option value="RECEIVED">รับเรื่องแล้ว</option>
                <option value="COMPLETED">เสร็จสิ้น</option>
                <option value="ARCHIVED">จัดเก็บแล้ว</option>
              </select>

              <select
                className="select-input"
                aria-label="กรองตามความเร่งด่วน"
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value as DocumentPriority | "")}
              >
                <option value="">ทุกระดับความด่วน</option>
                <option value="NORMAL">ปกติ</option>
                <option value="URGENT">ด่วน</option>
                <option value="CRITICAL">ด่วนที่สุด</option>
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
            <TableSkeleton rows={5} columns={6} />
          ) : documents.length === 0 ? (
            <EmptyState
              icon={<FileText size={24} />}
              title={hasFilters ? "ไม่พบเอกสารที่ตรงเงื่อนไข" : "ยังไม่มีเอกสารในระบบ"}
              description={
                hasFilters
                  ? "ลองเปลี่ยนคำค้นหาหรือล้างตัวกรองเพื่อดูรายการทั้งหมด"
                  : "กดสร้างเอกสารใหม่เพื่อออกเลขที่อัตโนมัติและส่งถึงผู้รับ"
              }
              action={
                hasFilters ? (
                  <button type="button" className="btn btn-secondary" onClick={clearFilters}>
                    ล้างตัวกรอง
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => setCreateOpen(true)}
                  >
                    <Plus size={16} />
                    <span>สร้างเอกสารใหม่</span>
                  </button>
                )
              }
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>เลขที่เอกสาร</th>
                    <th>เรื่อง</th>
                    <th>ประเภท</th>
                    <th>ความด่วน</th>
                    <th>สถานะ</th>
                    <th>ผู้ส่ง / ผู้รับ</th>
                    <th className="text-right">จัดการ</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.map((doc) => {
                    const st = DOC_STATUS_META[doc.status];
                    const pr = PRIORITY_META[doc.priority];
                    return (
                      <tr
                        key={doc.id}
                        className="clickable-row"
                        onClick={() => setSelectedDoc(doc)}
                      >
                        <td className="nowrap">
                          <code className="code-pill">{doc.doc_number}</code>
                        </td>
                        <td>
                          <div className="cell-primary">{doc.title}</div>
                          {doc.external_org && (
                            <div className="cell-secondary">หน่วยงาน: {doc.external_org}</div>
                          )}
                        </td>
                        <td className="nowrap">{DOC_TYPE_LABELS[doc.doc_type]}</td>
                        <td>
                          <StatusBadge label={pr.label} tone={pr.tone} />
                        </td>
                        <td>
                          <StatusBadge label={st.label} tone={st.tone} />
                        </td>
                        <td>
                          <div className="cell-primary">{doc.sender?.full_name ?? "—"}</div>
                          <div className="cell-secondary">
                            ผู้รับ {doc.recipients.length} คน
                          </div>
                        </td>
                        <td className="text-right">
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedDoc(doc);
                            }}
                          >
                            <Eye size={14} />
                            <span>รายละเอียด</span>
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Create Document Drawer */}
        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          variant="drawer"
          title="สร้างเอกสารใหม่ (ออกเลขที่อัตโนมัติ)"
          subtitle="ระบบจะออกเลขที่ IN/OUT/INT-YYYY-NNNN ให้อัตโนมัติเมื่อบันทึก"
        >
          <form className="form-stack" onSubmit={(e) => void handleCreateDocument(e)}>
            <div className="form-grid-2">
              <label className="field">
                <span>ประเภทเอกสาร</span>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value as DocumentType)}
                >
                  <option value="INTERNAL">บันทึกภายใน (INT)</option>
                  <option value="INCOMING">หนังสือรับเข้า (IN)</option>
                  <option value="OUTGOING">หนังสือส่งออก (OUT)</option>
                </select>
              </label>

              <label className="field">
                <span>ความเร่งด่วน</span>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as DocumentPriority)}
                >
                  <option value="NORMAL">ปกติ</option>
                  <option value="URGENT">ด่วน</option>
                  <option value="CRITICAL">ด่วนที่สุด</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span>ชื่อเรื่อง / หัวข้อเอกสาร</span>
              <input
                type="text"
                required
                placeholder="เช่น ขอความอนุเคราะห์ตรวจสอบแผนงบประมาณ"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>

            <label className="field">
              <span>รายละเอียด</span>
              <textarea
                className="textarea-input"
                rows={3}
                placeholder="สรุปสาระสำคัญของเอกสาร..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>

            <div className="form-grid-2">
              <label className="field">
                <span>แผนกปลายทาง</span>
                <select value={toDeptId} onChange={(e) => setToDeptId(e.target.value)}>
                  <option value="">— ไม่ระบุ —</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field">
                <span>สถานะเริ่มต้น</span>
                <select
                  value={initialStatus}
                  onChange={(e) => setInitialStatus(e.target.value as "DRAFT" | "SENT")}
                >
                  <option value="SENT">ส่งทันที (SENT)</option>
                  <option value="DRAFT">บันทึกฉบับร่าง (DRAFT)</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span>หน่วยงานภายนอก (ถ้ามี)</span>
              <input
                type="text"
                placeholder="เช่น สำนักงานพัฒนารัฐบาลดิจิทัล"
                value={externalOrg}
                onChange={(e) => setExternalOrg(e.target.value)}
              />
            </label>

            <div className="field">
              <span>เลือกผู้รับเอกสาร ({selectedRecipients.length} คน)</span>
              <div className="checkbox-list">
                {directory.map((person) => (
                  <label key={person.id} className="checkbox-item">
                    <input
                      type="checkbox"
                      checked={selectedRecipients.includes(person.id)}
                      onChange={() => toggleRecipient(person.id)}
                    />
                    <span>
                      <strong>{person.full_name}</strong>{" "}
                      <span className="muted-sm">
                        ({person.role}
                        {person.department ? ` · ${person.department.code}` : ""})
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setCreateOpen(false)}
              >
                ยกเลิก
              </button>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? "กำลังบันทึก..." : "บันทึกและออกเลขที่"}
              </button>
            </div>
          </form>
        </Modal>

        {/* Document Detail & Action Drawer */}
        <Modal
          open={selectedDoc !== null}
          onClose={() => setSelectedDoc(null)}
          variant="drawer"
          title={selectedDoc ? selectedDoc.doc_number : "รายละเอียดเอกสาร"}
          subtitle={selectedDoc?.title}
        >
          {selectedDoc && (
            <div className="detail-stack">
              <div className="detail-row">
                <span>สถานะ</span>
                <StatusBadge
                  label={DOC_STATUS_META[selectedDoc.status].label}
                  tone={DOC_STATUS_META[selectedDoc.status].tone}
                />
              </div>
              <div className="detail-row">
                <span>ประเภท / ความด่วน</span>
                <div className="inline-group">
                  <span className="dept-chip">{DOC_TYPE_LABELS[selectedDoc.doc_type]}</span>
                  <StatusBadge
                    label={PRIORITY_META[selectedDoc.priority].label}
                    tone={PRIORITY_META[selectedDoc.priority].tone}
                  />
                </div>
              </div>
              <div className="detail-row">
                <span>ผู้ส่ง</span>
                <span>{selectedDoc.sender?.full_name ?? "—"}</span>
              </div>
              <div className="detail-row">
                <span>แผนกต้นทาง → ปลายทาง</span>
                <span>
                  {selectedDoc.from_department?.code ?? "—"} →{" "}
                  {selectedDoc.to_department?.code ?? "—"}
                </span>
              </div>
              {selectedDoc.external_org && (
                <div className="detail-row">
                  <span>หน่วยงานภายนอก</span>
                  <span>{selectedDoc.external_org}</span>
                </div>
              )}
              {selectedDoc.description && (
                <div className="detail-block">
                  <div className="detail-block-label">รายละเอียด</div>
                  <div className="detail-text-box">{selectedDoc.description}</div>
                </div>
              )}

              {/* Sender Draft Send Button */}
              {selectedDoc.status === "DRAFT" &&
                user &&
                (selectedDoc.sender_id === user.id || user.role === "ADMIN") && (
                  <button
                    type="button"
                    className="btn btn-primary full-width"
                    disabled={busyAction}
                    onClick={() => void handleSendDraft(selectedDoc)}
                  >
                    <Send size={15} />
                    <span>ส่งเอกสารฉบับนี้ (เปลี่ยนเป็น SENT)</span>
                  </button>
                )}

              {/* Recipients Progress */}
              <div className="detail-block">
                <div className="detail-block-label">
                  รายชื่อผู้รับเอกสาร ({selectedDoc.recipients.length})
                </div>
                {selectedDoc.recipients.length === 0 ? (
                  <div className="muted-sm">ยังไม่ได้กำหนดผู้รับเอกสาร</div>
                ) : (
                  <div className="recipient-list">
                    {selectedDoc.recipients.map((rec) => {
                      const rm = RECIPIENT_META[rec.status];
                      return (
                        <div key={rec.id} className="recipient-card">
                          <div className="recipient-card-top">
                            <strong>{rec.recipient_user?.full_name ?? rec.recipient_user_id}</strong>
                            <StatusBadge label={rm.label} tone={rm.tone} />
                          </div>
                          {rec.note && <div className="muted-sm">หมายเหตุ: {rec.note}</div>}
                          {rec.action_at && (
                            <div className="muted-sm">
                              ดำเนินการเมื่อ {new Date(rec.action_at).toLocaleString("th-TH")}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Recipient Actions */}
              {canActAsRecipient(selectedDoc) && (
                <div className="action-box">
                  <div className="detail-block-label">การดำเนินการของผู้รับเอกสาร</div>
                  <input
                    type="text"
                    className="plain-input"
                    placeholder="หมายเหตุประกอบการรับทราบหรือส่งต่อ (ไม่บังคับ)"
                    value={actionNote}
                    onChange={(e) => setActionNote(e.target.value)}
                  />
                  <div className="inline-group">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={busyAction}
                      onClick={() => void handleRecipientAction(selectedDoc, "READ")}
                    >
                      <Eye size={14} />
                      <span>อ่านแล้ว</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={busyAction}
                      onClick={() => void handleRecipientAction(selectedDoc, "ACKNOWLEDGED")}
                    >
                      <CheckCircle2 size={14} />
                      <span>รับทราบแล้ว</span>
                    </button>
                  </div>
                  <div className="forward-row">
                    <select
                      className="select-input"
                      value={forwardUserId}
                      onChange={(e) => setForwardUserId(e.target.value)}
                      aria-label="เลือกผู้รับที่จะส่งต่อ"
                    >
                      <option value="">ส่งต่อเอกสารให้...</option>
                      {directory.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.full_name} ({p.role})
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={busyAction || !forwardUserId}
                      onClick={() => void handleRecipientAction(selectedDoc, "FORWARDED")}
                    >
                      <Forward size={14} />
                      <span>ส่งต่อ</span>
                    </button>
                  </div>
                </div>
              )}

              {/* Status Override for Sender / Manager / Admin */}
              {user &&
                (selectedDoc.sender_id === user.id ||
                  user.role === "ADMIN" ||
                  user.role === "MANAGER") && (
                  <div className="action-box">
                    <div className="detail-block-label">อัปเดตสถานะเอกสาร</div>
                    <div className="inline-group">
                      {(["RECEIVED", "COMPLETED", "ARCHIVED"] as const).map((st) => (
                        <button
                          key={st}
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busyAction || selectedDoc.status === st}
                          onClick={() => void handleChangeDocStatus(selectedDoc, st)}
                        >
                          {DOC_STATUS_META[st].label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
            </div>
          )}
        </Modal>
      </div>
    </Layout>
  );
}
