import { useEffect, useState } from "react";
import { AlertCircle, Download, ExternalLink, FileText } from "lucide-react";

import { apiClient, ApiError } from "../../api/client";
import { Modal } from "./Modal";

interface FilePreviewModalProps {
  fileUrl: string | null;
  title?: string;
  onClose: () => void;
}

export function FilePreviewModal({ fileUrl, title, onClose }: FilePreviewModalProps) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [contentType, setContentType] = useState<string>("");
  const [filename, setFilename] = useState<string>("attachment");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!fileUrl) {
      setBlobUrl(null);
      setError(null);
      return;
    }

    let cancelled = false;
    let createdUrl: string | null = null;
    setLoading(true);
    setError(null);

    apiClient
      .fetchFileBlob(fileUrl)
      .then((res) => {
        if (cancelled) {
          URL.revokeObjectURL(res.blobUrl);
          return;
        }
        createdUrl = res.blobUrl;
        setBlobUrl(res.blobUrl);
        setContentType(res.contentType);
        setFilename(res.filename);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.detail : "ไม่สามารถโหลดไฟล์แนบได้ กรุณาลองใหม่อีกครั้ง",
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [fileUrl]);

  const isPdf = contentType.includes("pdf") || filename.toLowerCase().endsWith(".pdf");
  const isImage = contentType.startsWith("image/");

  return (
    <Modal
      open={fileUrl !== null}
      onClose={onClose}
      variant="modal"
      size="lg"
      title={title ?? "เปิดดูไฟล์แนบ"}
      subtitle={filename}
      footer={
        blobUrl ? (
          <div className="inline-group end full-width">
            <a
              href={blobUrl}
              target="_blank"
              rel="noreferrer"
              className="btn btn-secondary btn-sm"
            >
              <ExternalLink size={14} />
              <span>เปิดในแท็บใหม่</span>
            </a>
            <a href={blobUrl} download={filename} className="btn btn-primary btn-sm">
              <Download size={14} />
              <span>ดาวน์โหลดไฟล์</span>
            </a>
          </div>
        ) : undefined
      }
    >
      {loading && (
        <div className="preview-loading">
          <div className="spinner" />
          <p className="muted">กำลังโหลดไฟล์แนบ...</p>
        </div>
      )}

      {error && (
        <div className="alert-banner error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && blobUrl && (
        <div className="file-preview-stage">
          {isPdf ? (
            <iframe
              src={blobUrl}
              title={title ?? filename}
              className="file-preview-iframe"
            />
          ) : isImage ? (
            <img src={blobUrl} alt={title ?? filename} className="file-preview-image" />
          ) : (
            <div className="preview-loading">
              <FileText size={28} />
              <p className="muted">ไม่รองรับการแสดงตัวอย่างไฟล์ชนิดนี้ กรุณากดดาวน์โหลด</p>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
