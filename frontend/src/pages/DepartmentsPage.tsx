import { useCallback, useEffect, useState } from "react";

import { apiClient, type Department, type User } from "../api/client";
import { Layout } from "../components/Layout";
import { DepartmentsSection } from "../components/sections/DepartmentsSection";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

export function DepartmentsPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [departments, setDepartments] = useState<Department[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadData = useCallback(
    async (manual = false) => {
      if (!user) return;
      if (manual) setRefreshing(true);
      try {
        const deptRes = await apiClient.getDepartments();
        setDepartments(deptRes);
        if (user.role === "ADMIN" || user.role === "MANAGER") {
          const usersRes = await apiClient.getUsers();
          setUsers(usersRes);
        }
        if (manual) toast.success("อัปเดตรายชื่อแผนกแล้ว");
      } catch (err) {
        toast.error(
          "โหลดข้อมูลแผนกไม่สำเร็จ",
          err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [user, toast],
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  if (!user) return null;

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <DepartmentsSection
        currentUser={user}
        departments={departments}
        users={users}
        isLoading={loading}
        onChanged={() => loadData(false)}
      />
    </Layout>
  );
}
