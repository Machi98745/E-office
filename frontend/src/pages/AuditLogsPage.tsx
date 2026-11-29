import { useState } from "react";

import { Layout } from "../components/Layout";
import { AuditLogsSection } from "../components/sections/AuditLogsSection";

export function AuditLogsPage() {
  const [refreshSignal, setRefreshSignal] = useState(0);

  return (
    <Layout onRefresh={() => setRefreshSignal((prev) => prev + 1)}>
      <AuditLogsSection refreshSignal={refreshSignal} />
    </Layout>
  );
}
