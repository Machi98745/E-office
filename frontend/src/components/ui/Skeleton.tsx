export function KpiSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="kpi-grid" aria-busy="true" aria-label="กำลังโหลดข้อมูลสรุป">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="surface-card kpi-card">
          <div className="kpi-top">
            <div className="skeleton skeleton-line w-28" />
            <div className="skeleton skeleton-circle" />
          </div>
          <div className="skeleton skeleton-value" />
          <div className="skeleton skeleton-line w-36" />
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5, columns = 5 }: { rows?: number; columns?: number }) {
  return (
    <div className="skeleton-table" aria-busy="true" aria-label="กำลังโหลดตารางข้อมูล">
      <div className="skeleton-table-header">
        {Array.from({ length: columns }).map((_, idx) => (
          <div key={idx} className="skeleton skeleton-line w-20" />
        ))}
      </div>
      {Array.from({ length: rows }).map((_, rowIdx) => (
        <div key={rowIdx} className="skeleton-table-row">
          {Array.from({ length: columns }).map((__, colIdx) => (
            <div
              key={colIdx}
              className={`skeleton skeleton-line ${colIdx === 0 ? "w-36" : "w-24"}`}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export function CardSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="modules-grid" aria-busy="true" aria-label="กำลังโหลดรายการ">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="surface-card module-card">
          <div className="skeleton skeleton-line w-36" />
          <div className="skeleton skeleton-line w-full" />
          <div className="skeleton skeleton-line w-28" />
        </div>
      ))}
    </div>
  );
}
