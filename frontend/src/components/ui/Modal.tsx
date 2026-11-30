import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  variant?: "modal" | "drawer";
  size?: "md" | "lg";
  children: ReactNode;
  footer?: ReactNode;
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  variant = "modal",
  size = "md",
  children,
  footer,
}: ModalProps) {
  useEffect(() => {
    if (!open) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  return (
    <div
      className={`overlay-backdrop overlay-${variant}`}
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className={`overlay-panel panel-${variant}${size === "lg" ? " panel-lg" : ""}`}>
        <div className="overlay-header">
          <div>
            <h2 className="overlay-title">{title}</h2>
            {subtitle && <p className="overlay-subtitle">{subtitle}</p>}
          </div>
          <button
            type="button"
            className="icon-btn subtle"
            aria-label="ปิดหน้าต่าง"
            onClick={onClose}
          >
            <X size={18} />
          </button>
        </div>

        <div className="overlay-body">{children}</div>

        {footer && <div className="overlay-footer">{footer}</div>}
      </div>
    </div>
  );
}
