import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  CheckCircle2,
  Eye,
  FileSignature,
  FileText,
  Forward,
  Paperclip,
  Plus,
  RotateCcw,
  Search,
  Send,
  Trash2,
  Upload,
  X,
  XCircle,
} from "lucide-react";

import {
  apiClient,
  ApiError,
  type Department,
  type DocumentConfidentiality,
  type DocumentEndorsement,
  type DocumentItem,
  type DocumentPriority,
  type DocumentStatus,
  type DocumentType,
  type EndorsementAction,
  type UserDirectoryItem,
} from "../api/client";
import { Layout } from "../components/Layout";
import { EmptyState } from "../components/ui/EmptyState";
import { FilePreviewModal } from "../components/ui/FilePreviewModal";
import { Modal } from "../components/ui/Modal";
import { TableSkeleton } from "../components/ui/Skeleton";
import { StatusBadge, type BadgeTone } from "../components/ui/StatusBadge";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

const DOC_TYPE_LABELS: Record<DocumentType, string> = {
  INCOMING: "หนังสือรับเข้า",
  OUTGOING: "หนังสือส่งออก",
  INTERNAL: "บันทึกภายใน",
};

const DOC_STATUS_META: Record<DocumentStatus, { label: string; tone: BadgeTone }> = {
  DRAFT: { label: "ฉบับร่าง / แก้ไข", tone: "neutral" },
  SENT: { label: "ส่งแล้ว", tone: "accent" },
  PENDING_APPROVAL: { label: "รอเกษียณ / ลงนาม", tone: "pending" },
  RECEIVED: { label: "รับเรื่องแล้ว", tone: "accent" },
  COMPLETED: { label: "อนุมัติ / เสร็จสิ้น", tone: "approved" },
  REJECTED: { label: "ไม่อนุมัติ", tone: "rejected" },
  ARCHIVED: { label: "จัดเก็บเข้าแฟ้ม", tone: "neutral" },
};

const PRIORITY_META: Record<DocumentPriority, { label: string; tone: BadgeTone }> = {
  NORMAL: { label: "ปกติ", tone: "neutral" },
  URGENT: { label: "ด่วน", tone: "pending" },
  VERY_URGENT: { label: "ด่วนมาก", tone: "pending" },
  CRITICAL: { label: "ด่วนที่สุด", tone: "rejected" },
};

const CONFIDENTIALITY_META: Record<DocumentConfidentiality, { label: string; tone: BadgeTone }> = {
  NORMAL: { label: "ปกติ", tone: "neutral" },
  CONFIDENTIAL: { label: "ลับ", tone: "pending" },
  SECRET: { label: "ลับมาก", tone: "rejected" },
};

const RECIPIENT_META = {
  PENDING: { label: "รอรับทราบ", tone: "pending" as BadgeTone },
  READ: { label: "อ่านแล้ว", tone: "accent" as BadgeTone },
  ACKNOWLEDGED: { label: "รับทราบแล้ว", tone: "approved" as BadgeTone },
  FORWARDED: { label: "ส่งต่อแล้ว", tone: "neutral" as BadgeTone },
};

const ENDORSEMENT_META: Record<EndorsementAction, { label: string; tone: BadgeTone }> = {
  PENDING: { label: "รอพิจารณา", tone: "pending" },
  ENDORSED: { label: "เกษียณเห็นชอบส่งต่อ", tone: "accent" },
  APPROVED: { label: "ลงนามอนุมัติแล้ว", tone: "approved" },
  REJECTED: { label: "ไม่อนุมัติ", tone: "rejected" },
  RETURNED: { label: "ส่งกลับแก้ไข", tone: "rejected" },
};

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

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
  const [officialBookNo, setOfficialBookNo] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<DocumentPriority>("NORMAL");
  const [confidentiality, setConfidentiality] = useState<DocumentConfidentiality>("NORMAL");
  const [initialStatus, setInitialStatus] = useState<"DRAFT" | "SENT">("SENT");
  const [toDeptId, setToDeptId] = useState("");
  const [externalOrg, setExternalOrg] = useState("");
  const [selectedRecipients, setSelectedRecipients] = useState<string[]>([]);
  const [endorserChain, setEndorserChain] = useState<string[]>([]);
  const [endorserPicker, setEndorserPicker] = useState("");
  const [uploadedFileUrl, setUploadedFileUrl] = useState<string | null>(null);
  const [uploadedFileMeta, setUploadedFileMeta] = useState<{ name: string; size: number } | null>(
    null,
  );
  const [uploadingFile, setUploadingFile] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Detail Drawer & Preview Modal
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [previewTarget, setPreviewTarget] = useState<{ url: string; title: string } | null>(null);
  const [actionNote, setActionNote] = useState("");
  const [forwardUserId, setForwardUserId] = useState("");
  const [endorseComment, setEndorseComment] = useState("");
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
        if (manual) toast.success("อัปเดตทะเบียนเอกสารแล้ว");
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

  function addEndorserStep() {
    if (!endorserPicker) return;
    if (endorserChain.includes(endorserPicker)) {
      toast.info("ผู้ลงนามนี้อยู่ในลำดับขั้นแล้ว");
      return;
    }
    setEndorserChain((prev) => [...prev, endorserPicker]);
    setEndorserPicker("");
  }

  function removeEndorserStep(uid: string) {
    setEndorserChain((prev) => prev.filter((id) => id !== uid));
  }

  async function handleFileSelect(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploadingFile(true);
    try {
      const uploaded = await apiClient.uploadFile(file);
      setUploadedFileUrl(uploaded.file_url);
      setUploadedFileMeta({ name: uploaded.original_name, size: uploaded.size });
      toast.success("อัปโหลดไฟล์แนบสำเร็จ", uploaded.original_name);
    } catch (err) {
      toast.error(
        "อัปโหลดไฟล์ไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "รองรับเฉพาะ PDF/PNG/JPG ขนาดไม่เกิน 10 MB",
      );
    } finally {
      setUploadingFile(false);
      event.target.value = "";
    }
  }

  async function handleCreateDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const created = await apiClient.createDocument({
        doc_type: docType,
        official_book_no: officialBookNo.trim() || null,
        title: title.trim(),
        description: description.trim() || null,
        priority,
        confidentiality,
        status: initialStatus,
        to_department_id: toDeptId || null,
        external_org: externalOrg.trim() || null,
        file_url: uploadedFileUrl,
        recipient_user_ids: selectedRecipients,
        endorser_user_ids: endorserChain,
      });
      toast.success(
        "ออกเลขทะเบียนเอกสารสำเร็จ",
        `${created.doc_number}${created.official_book_no ? ` (${created.official_book_no})` : ""}`,
      );
      setCreateOpen(false);
      setOfficialBookNo("");
      setTitle("");
      setDescription("");
      setExternalOrg("");
      setToDeptId("");
      setSelectedRecipients([]);
      setEndorserChain([]);
      setUploadedFileUrl(null);
      setUploadedFileMeta(null);
      setPriority("NORMAL");
      setConfidentiality("NORMAL");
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

  async function handleEndorseAction(
    doc: DocumentItem,
    step: DocumentEndorsement,
    action: "ENDORSED" | "APPROVED" | "REJECTED" | "RETURNED",
  ) {
    setBusyAction(true);
    try {
      const updated = await apiClient.endorseDocumentStep(doc.id, step.id, {
        action,
        comment: endorseComment.trim() || undefined,
      });
      setSelectedDoc(updated);
      setEndorseComment("");
      toast.success(
        ENDORSEMENT_META[action].label,
        `${doc.doc_number} • ขั้นที่ ${step.step_order}`,
      );
      await loadData(false);
    } catch (err) {
      toast.error(
        "ดำเนินการเกษียณหนังสือไม่สำเร็จ",
        err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด",
      );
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
      toast.success(
        "เปลี่ยนสถานะเอกสารแล้ว",
        `${doc.doc_number} → ${DOC_STATUS_META[nextStatus].label}`,
      );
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

  function findActiveEndorsementStep(doc: DocumentItem): DocumentEndorsement | null {
    if (doc.status !== "PENDING_APPROVAL" || doc.endorsements.length === 0) return null;
    const ordered = [...doc.endorsements].sort((a, b) => a.step_order - b.step_order);
    return ordered.find((step) => step.action === "PENDING") ?? null;
  }

  const canActAsRecipient = (doc: DocumentItem) => {
    if (!user) return false;
    if (user.role === "ADMIN" || user.role === "MANAGER") return true;
    return doc.recipients.some((r) => r.recipient_user_id === user.id);
  };

  const activeStep = selectedDoc ? findActiveEndorsementStep(selectedDoc) : null;
  const canActOnActiveStep = Boolean(
    activeStep &&
      user &&
      (activeStep.signer_id === user.id || user.role === "ADMIN"),
  );
  const isFinalEndorsementStep = Boolean(
    selectedDoc &&
      activeStep &&
      activeStep.step_order ===
        Math.max(...selectedDoc.endorsements.map((step) => step.step_order)),
  );

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <div className="stack-lg">
        <section className="surface-card">
          <div className="section-bar">
            <div>
              <h2 className="card-title">ทะเบียนสารบรรณอิเล็กทรอนิกส์ ({documents.length} ฉบับ)</h2>
              <p className="card-subtitle">
                เลขทะเบียน พ.ศ. + เลขที่หนังสือ อว, แนบไฟล์ PDF/รูปภาพจริง และเสนอเกษียณลงนามหลายลำดับขั้น
              </p>
            </div>
            <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
              <Plus size={16} />
              <span>ออกหนังสือ / บันทึกข้อความ</span>
            </button>
          </div>

          <div className="table-toolbar">
            <div className="search-input-wrap">
              <Search size={16} className="search-icon" aria-hidden="true" />
              <input
                type="search"
                className="search-input"
                placeholder="ค้นหาเลขทะเบียน พ.ศ., เลขที่ อว, ชื่อเรื่อง หรือหน่วยงาน..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
                aria-label="ค้นหาเอกสาร"
              />
            </div>

            <div className="toolbar-filters">
              <select
                className="select-input"
                aria-label="กรองตามประเภทหนังสือ"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value as DocumentType | "")}
              >
                <option value="">ทุกประเภท</option>
                <option value="INCOMING">หนังสือรับเข้า (รับ)</option>
                <option value="OUTGOING">หนังสือส่งออก (ส่ง)</option>
                <option value="INTERNAL">บันทึกภายใน (ภายใน)</option>
              </select>

              <select
                className="select-input"
                aria-label="กรองตามสถานะเอกสาร"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as DocumentStatus | "")}
              >
                <option value="">ทุกสถานะ</option>
                <option value="PENDING_APPROVAL">รอเกษียณ / ลงนาม</option>
                <option value="SENT">ส่งแล้ว</option>
                <option value="RECEIVED">รับเรื่องแล้ว</option>
                <option value="COMPLETED">อนุมัติ / เสร็จสิ้น</option>
                <option value="REJECTED">ไม่อนุมัติ</option>
                <option value="DRAFT">ฉบับร่าง</option>
                <option value="ARCHIVED">จัดเก็บแล้ว</option>
              </select>

              <select
                className="select-input"
                aria-label="กรองตามชั้นความเร็ว"
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value as DocumentPriority | "")}
              >
                <option value="">ทุกชั้นความเร็ว</option>
                <option value="NORMAL">ปกติ</option>
                <option value="URGENT">ด่วน</option>
                <option value="VERY_URGENT">ด่วนมาก</option>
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
            <TableSkeleton rows={5} columns={7} />
          ) : documents.length === 0 ? (
            <EmptyState
              icon={<FileText size={24} />}
              title={hasFilters ? "ไม่พบเอกสารที่ตรงเงื่อนไข" : "ยังไม่มีหนังสือในระบบสารบรรณ"}
              description={
                hasFilters
                  ? "ลองเปลี่ยนคำค้นหาหรือล้างตัวกรองเพื่อดูรายการทั้งหมด"
                  : "กดปุ่มออกหนังสือใหม่เพื่อออกเลขทะเบียน พ.ศ. อัตโนมัติ แนบ PDF และส่งเสนอลงนาม"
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
                    <span>ออกหนังสือ / บันทึกข้อความ</span>
                  </button>
                )
              }
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>เลขทะเบียน / เลข อว</th>
                    <th>เรื่อง</th>
                    <th>ชั้นความเร็ว / ลับ</th>
                    <th>สถานะ</th>
                    <th>การเกษียณ / ผู้รับ</th>
                    <th className="text-right">จัดการ</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.map((doc) => {
                    const st = DOC_STATUS_META[doc.status];
                    const pr = PRIORITY_META[doc.priority];
                    const cf = CONFIDENTIALITY_META[doc.confidentiality];
                    const myTurn =
                      user &&
                      findActiveEndorsementStep(doc)?.signer_id === user.id;
                    return (
                      <tr
                        key={doc.id}
                        className="clickable-row"
                        onClick={() => setSelectedDoc(doc)}
                      >
                        <td className="nowrap">
                          <div>
                            <code className="code-pill">{doc.doc_number}</code>
                          </div>
                          {doc.official_book_no && (
                            <div className="cell-secondary">{doc.official_book_no}</div>
                          )}
                        </td>
                        <td>
                          <div className="cell-primary">
                            {doc.title}
                            {doc.file_url && (
                              <span className="attach-indicator" title="มีไฟล์แนบ PDF/รูปภาพ">
                                <Paperclip size={13} />
                              </span>
                            )}
                          </div>
                          <div className="cell-secondary">
                            {DOC_TYPE_LABELS[doc.doc_type]}
                            {doc.external_org ? ` • ${doc.external_org}` : ""}
                            {doc.sender ? ` • โดย ${doc.sender.full_name}` : ""}
                          </div>
                        </td>
                        <td className="nowrap">
                          <div className="inline-group">
                            <StatusBadge label={pr.label} tone={pr.tone} />
                            {doc.confidentiality !== "NORMAL" && (
                              <StatusBadge label={cf.label} tone={cf.tone} />
                            )}
                          </div>
                        </td>
                        <td>
                          <div className="stack-xs">
                            <StatusBadge label={st.label} tone={st.tone} />
                            {myTurn && (
                              <span className="turn-pill">ถึงคิวคุณพิจารณา</span>
                            )}
                          </div>
                        </td>
                        <td className="nowrap">
                          {doc.endorsements.length > 0 ? (
                            <div className="cell-primary">
                              เกษียณ {doc.endorsements.filter((e) => e.action !== "PENDING").length}/
                              {doc.endorsements.length} ขั้น
                            </div>
                          ) : (
                            <div className="cell-secondary">ไม่มีสายลงนาม</div>
                          )}
                          <div className="cell-secondary">ผู้รับ {doc.recipients.length} คน</div>
                        </td>
                        <td className="text-right nowrap">
                          <div className="inline-group end">
                            {doc.file_url && (
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                title="เปิดดูไฟล์แนบ"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setPreviewTarget({
                                    url: doc.file_url!,
                                    title: `${doc.doc_number} — ${doc.title}`,
                                  });
                                }}
                              >
                                <Paperclip size={14} />
                                <span>ไฟล์</span>
                              </button>
                            )}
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

        {/* Create Document Drawer */}
        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          variant="drawer"
          title="ออกหนังสือ / บันทึกข้อความ"
          subtitle="ออกเลขทะเบียน พ.ศ. อัตโนมัติ แนบไฟล์ PDF และกำหนดสายเกษียณลงนามได้"
        >
          <form className="form-stack" onSubmit={(e) => void handleCreateDocument(e)}>
            <div className="form-grid-2">
              <label className="field">
                <span>ประเภทหนังสือ</span>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value as DocumentType)}
                >
                  <option value="INTERNAL">บันทึกภายใน (ภายใน-พ.ศ.)</option>
                  <option value="INCOMING">หนังสือรับเข้า (รับ-พ.ศ.)</option>
                  <option value="OUTGOING">หนังสือส่งออก (ส่ง-พ.ศ.)</option>
                </select>
              </label>

              <label className="field">
                <span>เลขที่หนังสือราชการ (อว)</span>
                <input
                  type="text"
                  placeholder="เว้นว่างให้ออก อว 6601.xx อัตโนมัติ"
                  value={officialBookNo}
                  onChange={(e) => setOfficialBookNo(e.target.value)}
                />
              </label>
            </div>

            <div className="form-grid-2">
              <label className="field">
                <span>ชั้นความเร็ว (4 ระดับ)</span>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as DocumentPriority)}
                >
                  <option value="NORMAL">ปกติ</option>
                  <option value="URGENT">ด่วน</option>
                  <option value="VERY_URGENT">ด่วนมาก</option>
                  <option value="CRITICAL">ด่วนที่สุด</option>
                </select>
              </label>

              <label className="field">
                <span>ชั้นความลับ</span>
                <select
                  value={confidentiality}
                  onChange={(e) => setConfidentiality(e.target.value as DocumentConfidentiality)}
                >
                  <option value="NORMAL">ปกติ</option>
                  <option value="CONFIDENTIAL">ลับ</option>
                  <option value="SECRET">ลับมาก</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span>ชื่อเรื่อง</span>
              <input
                type="text"
                required
                placeholder="เช่น ขออนุมัติจัดโครงการอบรมเชิงปฏิบัติการด้าน AI"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>

            <label className="field">
              <span>สาระสำคัญ / รายละเอียด</span>
              <textarea
                className="textarea-input"
                rows={3}
                placeholder="สรุปสาระสำคัญของหนังสือหรือบันทึกข้อความ..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>

            <div className="form-grid-2">
              <label className="field">
                <span>หน่วยงานปลายทาง</span>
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
                  <option value="SENT">
                    {endorserChain.length > 0 ? "เสนอเกษียณ / ลงนามทันที" : "ส่งออกทันที"}
                  </option>
                  <option value="DRAFT">บันทึกฉบับร่าง (DRAFT)</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span>หน่วยงานภายนอก (ถ้ามี)</span>
              <input
                type="text"
                placeholder="เช่น สำนักงานปลัดกระทรวง อว."
                value={externalOrg}
                onChange={(e) => setExternalOrg(e.target.value)}
              />
            </label>

            {/* Real File Upload (PDF / Image) */}
            <div className="field">
              <span>ไฟล์แนบเอกสาร (PDF / PNG / JPG ไม่เกิน 10 MB)</span>
              <div className="upload-box">
                <label className="btn btn-secondary btn-sm upload-trigger">
                  <Upload size={14} />
                  <span>{uploadingFile ? "กำลังอัปโหลด..." : "เลือกไฟล์ PDF / รูปภาพ"}</span>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                    disabled={uploadingFile}
                    onChange={(e) => void handleFileSelect(e)}
                    hidden
                  />
                </label>
                {uploadedFileMeta ? (
                  <div className="upload-meta">
                    <Paperclip size={14} />
                    <span>
                      {uploadedFileMeta.name} ({formatFileSize(uploadedFileMeta.size)})
                    </span>
                    <button
                      type="button"
                      className="icon-btn subtle"
                      aria-label="ลบไฟล์แนบ"
                      onClick={() => {
                        setUploadedFileUrl(null);
                        setUploadedFileMeta(null);
                      }}
                    >
                      <X size={14} />
                    </button>
                  </div>
                ) : (
                  <span className="muted-sm">ยังไม่ได้แนบไฟล์</span>
                )}
              </div>
            </div>

            {/* Multi-step Endorsement Chain Builder */}
            <div className="field">
              <span>สายการเกษียณหนังสือ / เสนอลงนาม ({endorserChain.length} ลำดับขั้น)</span>
              <div className="forward-row">
                <select
                  className="select-input"
                  value={endorserPicker}
                  onChange={(e) => setEndorserPicker(e.target.value)}
                  aria-label="เลือกผู้เกษียณหรือผู้ลงนาม"
                >
                  <option value="">เลือกผู้เกษียณ / ผู้ลงนามตามลำดับ...</option>
                  {directory.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name} {p.job_title ? `(${p.job_title})` : `(${p.role})`}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={!endorserPicker}
                  onClick={addEndorserStep}
                >
                  <Plus size={14} />
                  <span>เพิ่มขั้น</span>
                </button>
              </div>
              {endorserChain.length > 0 && (
                <div className="endorser-builder-list">
                  {endorserChain.map((uid, idx) => {
                    const person = directory.find((p) => p.id === uid);
                    return (
                      <div key={uid} className="endorser-builder-item">
                        <span className="step-num">ขั้น {idx + 1}</span>
                        <div className="endorser-builder-info">
                          <strong>{person?.full_name ?? uid}</strong>
                          {person?.job_title && (
                            <span className="muted-sm">{person.job_title}</span>
                          )}
                        </div>
                        <button
                          type="button"
                          className="icon-btn subtle"
                          aria-label="ลบผู้ลงนาม"
                          onClick={() => removeEndorserStep(uid)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="field">
              <span>ผู้รับทราบเอกสาร ({selectedRecipients.length} คน)</span>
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
                        ({person.job_title ?? person.role}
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
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || uploadingFile}
              >
                {submitting ? "กำลังบันทึก..." : "บันทึกและออกเลขทะเบียน"}
              </button>
            </div>
          </form>
        </Modal>

        {/* Document Detail, PDF Preview & Endorsement Timeline Drawer */}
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
                <span>สถานะเอกสาร</span>
                <StatusBadge
                  label={DOC_STATUS_META[selectedDoc.status].label}
                  tone={DOC_STATUS_META[selectedDoc.status].tone}
                />
              </div>
              {selectedDoc.official_book_no && (
                <div className="detail-row">
                  <span>เลขที่หนังสือราชการ</span>
                  <code className="code-pill">{selectedDoc.official_book_no}</code>
                </div>
              )}
              <div className="detail-row">
                <span>ชั้นความเร็ว / ความลับ</span>
                <div className="inline-group">
                  <StatusBadge
                    label={PRIORITY_META[selectedDoc.priority].label}
                    tone={PRIORITY_META[selectedDoc.priority].tone}
                  />
                  <StatusBadge
                    label={CONFIDENTIALITY_META[selectedDoc.confidentiality].label}
                    tone={CONFIDENTIALITY_META[selectedDoc.confidentiality].tone}
                  />
                </div>
              </div>
              <div className="detail-row">
                <span>ผู้เสนอ / ผู้ส่ง</span>
                <span>
                  {selectedDoc.sender?.full_name ?? "—"}
                  {selectedDoc.sender?.job_title ? ` (${selectedDoc.sender.job_title})` : ""}
                </span>
              </div>
              <div className="detail-row">
                <span>หน่วยงานต้นทาง → ปลายทาง</span>
                <span>
                  {selectedDoc.from_department?.name ?? "—"} →{" "}
                  {selectedDoc.to_department?.name ?? "—"}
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
                  <div className="detail-block-label">สาระสำคัญ</div>
                  <div className="detail-text-box">{selectedDoc.description}</div>
                </div>
              )}

              {/* Attachment Button */}
              {selectedDoc.file_url && (
                <button
                  type="button"
                  className="btn btn-secondary full-width"
                  onClick={() =>
                    setPreviewTarget({
                      url: selectedDoc.file_url!,
                      title: `${selectedDoc.doc_number} — ${selectedDoc.title}`,
                    })
                  }
                >
                  <Paperclip size={15} />
                  <span>เปิดดูไฟล์แนบ (PDF / รูปภาพ)</span>
                </button>
              )}

              {/* Send Draft */}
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
                    <span>ส่งเอกสาร / เสนอพิจารณา</span>
                  </button>
                )}

              {/* Endorsement Timeline (เกษียณหนังสือและเสนอลงนามหลายขั้น) */}
              {selectedDoc.endorsements.length > 0 && (
                <div className="detail-block">
                  <div className="detail-block-label">
                    <FileSignature size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
                    เส้นทางเกษียณหนังสือและเสนอลงนาม ({selectedDoc.endorsements.length} ขั้น)
                  </div>
                  <div className="timeline-list">
                    {selectedDoc.endorsements.map((step) => {
                      const em = ENDORSEMENT_META[step.action];
                      const isCurrentTurn = activeStep?.id === step.id;
                      return (
                        <div
                          key={step.id}
                          className={`timeline-card ${isCurrentTurn ? "active-step" : ""}`}
                        >
                          <div className="timeline-top">
                            <span className="step-num">ขั้นที่ {step.step_order}</span>
                            <StatusBadge label={em.label} tone={em.tone} />
                          </div>
                          <div className="cell-primary">{step.signer_name ?? step.signer_id}</div>
                          {step.signer_title && (
                            <div className="cell-secondary">{step.signer_title}</div>
                          )}
                          {step.comment && (
                            <div className="timeline-comment">“{step.comment}”</div>
                          )}
                          {step.acted_at && (
                            <div className="muted-sm">
                              บันทึกเมื่อ {new Date(step.acted_at).toLocaleString("th-TH")}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {canActOnActiveStep && activeStep && (
                    <div className="action-box endorse-box">
                      <div className="detail-block-label">
                        บันทึกข้อความเกษียณ / การลงนาม (ขั้นที่ {activeStep.step_order})
                      </div>
                      <textarea
                        className="textarea-input"
                        rows={2}
                        placeholder="กรอกความเห็นประกอบการเกษียณหรือลงนาม เช่น เห็นควรอนุมัติตามเสนอ..."
                        value={endorseComment}
                        onChange={(e) => setEndorseComment(e.target.value)}
                      />
                      <div className="endorse-btn-grid">
                        {!isFinalEndorsementStep && (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={busyAction}
                            onClick={() =>
                              void handleEndorseAction(selectedDoc, activeStep, "ENDORSED")
                            }
                          >
                            <Forward size={14} />
                            <span>เกษียณเห็นชอบส่งต่อ</span>
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-approve btn-sm"
                          disabled={busyAction}
                          onClick={() =>
                            void handleEndorseAction(selectedDoc, activeStep, "APPROVED")
                          }
                        >
                          <CheckCircle2 size={14} />
                          <span>ลงนามอนุมัติ</span>
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          disabled={busyAction}
                          onClick={() =>
                            void handleEndorseAction(selectedDoc, activeStep, "RETURNED")
                          }
                        >
                          <RotateCcw size={14} />
                          <span>ส่งกลับแก้ไข</span>
                        </button>
                        <button
                          type="button"
                          className="btn btn-reject btn-sm"
                          disabled={busyAction}
                          onClick={() =>
                            void handleEndorseAction(selectedDoc, activeStep, "REJECTED")
                          }
                        >
                          <XCircle size={14} />
                          <span>ไม่อนุมัติ</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Recipients Progress */}
              <div className="detail-block">
                <div className="detail-block-label">
                  ผู้รับทราบเอกสาร ({selectedDoc.recipients.length})
                </div>
                {selectedDoc.recipients.length === 0 ? (
                  <div className="muted-sm">ยังไม่ได้กำหนดผู้รับทราบ</div>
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
                  <div className="detail-block-label">การรับทราบ / ส่งต่อเอกสาร</div>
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
                          {p.full_name} {p.job_title ? `(${p.job_title})` : `(${p.role})`}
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
                    <div className="detail-block-label">อัปเดตสถานะสารบรรณ</div>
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

        <FilePreviewModal
          fileUrl={previewTarget?.url ?? null}
          title={previewTarget?.title}
          onClose={() => setPreviewTarget(null)}
        />
      </div>
    </Layout>
  );
}
