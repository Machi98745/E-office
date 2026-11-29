import { useCallback, useEffect, useState } from "react";

import { apiClient, type Department, type User } from "../api/client";
import { Layout } from "../components/Layout";
import { UsersSection } from "../components/sections/UsersSection";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

export function UsersPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [users, setUsers] = useState<User[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadData = useCallback(
    async (manual = false) => {
      if (manual) setRefreshing(true);
      try {
        const [usersRes, deptRes] = await Promise.all([
          apiClient.getUsers(),
          apiClient.getDepartments(),
        ]);
        setUsers(usersRes);
        setDepartments(deptRes);
        if (manual) toast.success("อัปเดตรายชื่อผู้ใช้แล้ว");
      } catch (err) {
        toast.error(
          "โหลดข้อมูลผู้ใช้ไม่สำเร็จ",
          err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [toast],
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  if (!user) return null;

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <UsersSection
        currentUser={user}
        users={users}
        departments={departments}
        isLoading={loading}
        onChanged={() => loadData(false)}
      />
    </Layout>
  );
}
