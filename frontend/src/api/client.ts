export type UserRole = "ADMIN" | "MANAGER" | "STAFF";
export type DocumentType = "INCOMING" | "OUTGOING" | "INTERNAL";
export type DocumentPriority = "NORMAL" | "URGENT" | "VERY_URGENT" | "CRITICAL";
export type DocumentConfidentiality = "NORMAL" | "CONFIDENTIAL" | "SECRET";
export type DocumentStatus =
  | "DRAFT"
  | "SENT"
  | "PENDING_APPROVAL"
  | "RECEIVED"
  | "COMPLETED"
  | "REJECTED"
  | "ARCHIVED";
export type RecipientStatus = "PENDING" | "READ" | "ACKNOWLEDGED" | "FORWARDED";
export type EndorsementAction = "PENDING" | "ENDORSED" | "APPROVED" | "REJECTED" | "RETURNED";
export type LeaveStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";
export type BookingStatus = "CONFIRMED" | "CANCELLED";

export interface Department {
  id: string;
  code: string;
  name: string;
  created_at: string;
}

export interface UserDirectoryItem {
  id: string;
  email: string;
  full_name: string;
  job_title: string | null;
  role: UserRole;
  department?: Department | null;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  job_title: string | null;
  role: UserRole;
  department_id: string | null;
  manager_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  department?: Department | null;
}

export interface UserCreatePayload {
  email: string;
  password: string;
  full_name: string;
  job_title?: string | null;
  role: UserRole;
  department_id?: string | null;
  manager_id?: string | null;
  is_active?: boolean;
}

export interface UserUpdatePayload {
  full_name?: string;
  job_title?: string | null;
  role?: UserRole;
  department_id?: string | null;
  manager_id?: string | null;
  is_active?: boolean;
}

export interface DepartmentCreatePayload {
  code: string;
  name: string;
}

export interface AuthResponse {
  user: User;
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface HealthResponse {
  status: string;
  database: string;
}

export interface FileUploadResponse {
  file_url: string;
  original_name: string;
  content_type: string;
  size: number;
}

export interface DashboardSummary {
  departments_count: number;
  users_count: number;
  active_users_count: number;
  documents_count: number;
  pending_endorsements_count: number;
  pending_leaves_count: number;
  my_leaves_count: number;
  active_rooms_count: number;
  upcoming_bookings_count: number;
  audit_logs_count: number | null;
}

export interface DocumentRecipient {
  id: string;
  document_id: string;
  recipient_user_id: string;
  status: RecipientStatus;
  note: string | null;
  action_at: string | null;
  created_at: string;
  recipient_user?: UserDirectoryItem | null;
}

export interface DocumentEndorsement {
  id: string;
  document_id: string;
  step_order: number;
  signer_id: string;
  signer_name: string | null;
  signer_title: string | null;
  signer_role: UserRole | null;
  action: EndorsementAction;
  comment: string | null;
  acted_at: string | null;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  doc_number: string;
  official_book_no: string | null;
  doc_type: DocumentType;
  title: string;
  description: string | null;
  priority: DocumentPriority;
  confidentiality: DocumentConfidentiality;
  status: DocumentStatus;
  file_url: string | null;
  sender_id: string;
  from_department_id: string | null;
  to_department_id: string | null;
  external_org: string | null;
  created_at: string;
  updated_at: string;
  sender?: UserDirectoryItem | null;
  from_department?: Department | null;
  to_department?: Department | null;
  recipients: DocumentRecipient[];
  endorsements: DocumentEndorsement[];
}

export interface DocumentCreatePayload {
  doc_type: DocumentType;
  title: string;
  official_book_no?: string | null;
  description?: string | null;
  priority?: DocumentPriority;
  confidentiality?: DocumentConfidentiality;
  status?: "DRAFT" | "SENT" | "PENDING_APPROVAL";
  from_department_id?: string | null;
  to_department_id?: string | null;
  external_org?: string | null;
  file_url?: string | null;
  recipient_user_ids?: string[];
  endorser_user_ids?: string[];
}

export interface LeaveType {
  id: string;
  code: string;
  name: string;
  max_days_per_year: number;
  requires_document: boolean;
}

export interface LeaveBalanceItem {
  leave_type: LeaveType;
  year: number;
  max_days_per_year: number;
  used_days: number;
  pending_days: number;
  remaining_days: number;
}

export interface LeaveRequestItem {
  id: string;
  employee_id: string;
  leave_type_id: string;
  start_date: string;
  end_date: string;
  total_days: number;
  reason: string;
  attachment_url: string | null;
  status: LeaveStatus;
  approver_id: string | null;
  approver_comment: string | null;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
  employee?: UserDirectoryItem | null;
  leave_type?: LeaveType | null;
  approver?: UserDirectoryItem | null;
}

export interface LeaveCreatePayload {
  leave_type_id: string;
  start_date: string;
  end_date: string;
  total_days?: number;
  reason: string;
  attachment_url?: string | null;
}

export interface MeetingRoom {
  id: string;
  code: string;
  name: string;
  location: string | null;
  capacity: number;
  equipment: string[];
  is_active: boolean;
  created_at: string;
}

export interface MeetingRoomCreatePayload {
  code: string;
  name: string;
  location?: string | null;
  capacity: number;
  equipment?: string[];
  is_active?: boolean;
}

export interface RoomBookingItem {
  id: string;
  room_id: string;
  booked_by: string;
  title: string;
  description: string | null;
  start_time: string;
  end_time: string;
  status: BookingStatus;
  created_at: string;
  updated_at: string;
  room?: MeetingRoom | null;
  booker?: UserDirectoryItem | null;
}

export interface RoomBookingCreatePayload {
  room_id: string;
  title: string;
  description?: string | null;
  start_time: string;
  end_time: string;
}

export interface AuditLogItem {
  id: string;
  actor_id: string | null;
  actor_name: string | null;
  actor_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface AuditLogQuery {
  limit?: number;
  offset?: number;
  action?: string;
  entity_type?: string;
  actor_id?: string;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/$/, "");
const ACCESS_TOKEN_KEY = "eoffice_access_token";
const REFRESH_TOKEN_KEY = "eoffice_refresh_token";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export const tokenStorage = {
  getAccessToken(): string | null {
    return localStorage.getItem(ACCESS_TOKEN_KEY);
  },
  getRefreshToken(): string | null {
    return localStorage.getItem(REFRESH_TOKEN_KEY);
  },
  setTokens(accessToken: string, refreshToken: string): void {
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  },
  clear(): void {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

let inflightRefresh: Promise<AuthResponse | null> | null = null;

async function extractErrorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: string };
      if (first?.msg) {
        return first.msg;
      }
    }
  } catch {
    // Fallback to HTTP status text
  }
  return response.statusText || `Request failed (${response.status})`;
}

async function tryRefreshTokens(): Promise<AuthResponse | null> {
  const refreshToken = tokenStorage.getRefreshToken();
  if (!refreshToken) {
    return null;
  }
  if (!inflightRefresh) {
    inflightRefresh = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          tokenStorage.clear();
          return null;
        }
        const data = (await res.json()) as AuthResponse;
        tokenStorage.setTokens(data.access_token, data.refresh_token);
        return data;
      } catch {
        return null;
      } finally {
        inflightRefresh = null;
      }
    })();
  }
  return inflightRefresh;
}

interface RequestOptions extends RequestInit {
  auth?: boolean;
  retryOnUnauthorized?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { auth = true, retryOnUnauthorized = true, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);

  const isFormData = typeof FormData !== "undefined" && rest.body instanceof FormData;
  if (rest.body && !isFormData && !mergedHeaders.has("Content-Type")) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (auth) {
    const accessToken = tokenStorage.getAccessToken();
    if (accessToken) {
      mergedHeaders.set("Authorization", `Bearer ${accessToken}`);
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });

  if (response.status === 401 && auth && retryOnUnauthorized) {
    const refreshed = await tryRefreshTokens();
    if (refreshed) {
      return apiRequest<T>(path, { ...options, retryOnUnauthorized: false });
    }
  }

  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

async function fetchAuthenticatedFile(
  fileUrl: string,
  retryOnUnauthorized = true,
): Promise<{ blobUrl: string; contentType: string; filename: string }> {
  const targetUrl = fileUrl.startsWith("http")
    ? fileUrl
    : fileUrl.startsWith("/api/")
      ? fileUrl
      : `${API_BASE}${fileUrl.startsWith("/") ? "" : "/"}${fileUrl}`;

  const headers = new Headers();
  const token = tokenStorage.getAccessToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(targetUrl, { headers });
  if (response.status === 401 && retryOnUnauthorized) {
    const refreshed = await tryRefreshTokens();
    if (refreshed) {
      return fetchAuthenticatedFile(fileUrl, false);
    }
  }
  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new ApiError(response.status, detail);
  }

  const blob = await response.blob();
  const contentType = response.headers.get("Content-Type") ?? blob.type ?? "application/octet-stream";
  const filename = targetUrl.split("/").pop() || "attachment";
  const blobUrl = URL.createObjectURL(blob);
  return { blobUrl, contentType, filename };
}

export const apiClient = {
  getHealth(): Promise<HealthResponse> {
    return apiRequest<HealthResponse>("/health", { auth: false });
  },

  getDashboardSummary(): Promise<DashboardSummary> {
    return apiRequest<DashboardSummary>("/dashboard/summary");
  },

  login(email: string, password: string): Promise<AuthResponse> {
    return apiRequest<AuthResponse>("/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email, password }),
    });
  },

  register(payload: {
    email: string;
    password: string;
    full_name: string;
  }): Promise<AuthResponse> {
    return apiRequest<AuthResponse>("/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify(payload),
    });
  },

  logout(refreshToken: string | null): Promise<{ message: string }> {
    return apiRequest<{ message: string }>("/auth/logout", {
      method: "POST",
      retryOnUnauthorized: false,
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  },

  getMe(): Promise<User> {
    return apiRequest<User>("/auth/me");
  },

  uploadFile(file: File): Promise<FileUploadResponse> {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<FileUploadResponse>("/files/upload", {
      method: "POST",
      body: formData,
    });
  },

  fetchFileBlob(fileUrl: string): Promise<{ blobUrl: string; contentType: string; filename: string }> {
    return fetchAuthenticatedFile(fileUrl);
  },

  getDepartments(): Promise<Department[]> {
    return apiRequest<Department[]>("/departments");
  },

  createDepartment(payload: DepartmentCreatePayload): Promise<Department> {
    return apiRequest<Department>("/departments", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getUserDirectory(): Promise<UserDirectoryItem[]> {
    return apiRequest<UserDirectoryItem[]>("/users/directory");
  },

  getUsers(): Promise<User[]> {
    return apiRequest<User[]>("/users");
  },

  createUser(payload: UserCreatePayload): Promise<User> {
    return apiRequest<User>("/users", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateUser(userId: string, payload: UserUpdatePayload): Promise<User> {
    return apiRequest<User>(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  // Documents
  getDocuments(params?: {
    doc_type?: DocumentType | "";
    status?: DocumentStatus | "";
    priority?: DocumentPriority | "";
    confidentiality?: DocumentConfidentiality | "";
    q?: string;
  }): Promise<DocumentItem[]> {
    const qs = new URLSearchParams();
    if (params?.doc_type) qs.set("doc_type", params.doc_type);
    if (params?.status) qs.set("status", params.status);
    if (params?.priority) qs.set("priority", params.priority);
    if (params?.confidentiality) qs.set("confidentiality", params.confidentiality);
    if (params?.q?.trim()) qs.set("q", params.q.trim());
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<DocumentItem[]>(`/documents${suffix}`);
  },

  createDocument(payload: DocumentCreatePayload): Promise<DocumentItem> {
    return apiRequest<DocumentItem>("/documents", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  sendDocument(docId: string, recipientUserIds: string[] = []): Promise<DocumentItem> {
    return apiRequest<DocumentItem>(`/documents/${docId}/send`, {
      method: "POST",
      body: JSON.stringify({ recipient_user_ids: recipientUserIds }),
    });
  },

  documentRecipientAction(
    docId: string,
    payload: {
      action: "READ" | "ACKNOWLEDGED" | "FORWARDED";
      note?: string;
      forward_to_user_ids?: string[];
    },
  ): Promise<DocumentItem> {
    return apiRequest<DocumentItem>(`/documents/${docId}/recipients/action`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  endorseDocumentStep(
    docId: string,
    stepId: string,
    payload: {
      action: "ENDORSED" | "APPROVED" | "REJECTED" | "RETURNED";
      comment?: string;
    },
  ): Promise<DocumentItem> {
    return apiRequest<DocumentItem>(`/documents/${docId}/endorsements/${stepId}/action`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateDocumentStatus(
    docId: string,
    status: "SENT" | "PENDING_APPROVAL" | "RECEIVED" | "COMPLETED" | "REJECTED" | "ARCHIVED",
  ): Promise<DocumentItem> {
    return apiRequest<DocumentItem>(`/documents/${docId}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
  },

  // Leaves
  getLeaveTypes(): Promise<LeaveType[]> {
    return apiRequest<LeaveType[]>("/leaves/types");
  },

  getLeaveBalances(year?: number): Promise<LeaveBalanceItem[]> {
    const suffix = year ? `?year=${year}` : "";
    return apiRequest<LeaveBalanceItem[]>(`/leaves/balances${suffix}`);
  },

  getLeaves(params?: { status?: LeaveStatus | ""; scope?: "mine" | "team" | "all" }): Promise<
    LeaveRequestItem[]
  > {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.scope) qs.set("scope", params.scope);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<LeaveRequestItem[]>(`/leaves${suffix}`);
  },

  createLeave(payload: LeaveCreatePayload): Promise<LeaveRequestItem> {
    return apiRequest<LeaveRequestItem>("/leaves", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  decideLeave(
    leaveId: string,
    payload: { decision: "APPROVED" | "REJECTED"; comment?: string },
  ): Promise<LeaveRequestItem> {
    return apiRequest<LeaveRequestItem>(`/leaves/${leaveId}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  cancelLeave(leaveId: string): Promise<LeaveRequestItem> {
    return apiRequest<LeaveRequestItem>(`/leaves/${leaveId}/cancel`, {
      method: "POST",
    });
  },

  // Meeting Rooms & Bookings
  getRooms(includeInactive = false): Promise<MeetingRoom[]> {
    return apiRequest<MeetingRoom[]>(`/rooms?include_inactive=${includeInactive}`);
  },

  createRoom(payload: MeetingRoomCreatePayload): Promise<MeetingRoom> {
    return apiRequest<MeetingRoom>("/rooms", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getBookings(params?: {
    room_id?: string;
    date?: string;
    status?: BookingStatus | "";
    mine?: boolean;
  }): Promise<RoomBookingItem[]> {
    const qs = new URLSearchParams();
    if (params?.room_id) qs.set("room_id", params.room_id);
    if (params?.date) qs.set("date", params.date);
    if (params?.status) qs.set("status", params.status);
    if (params?.mine) qs.set("mine", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<RoomBookingItem[]>(`/bookings${suffix}`);
  },

  createBooking(payload: RoomBookingCreatePayload): Promise<RoomBookingItem> {
    return apiRequest<RoomBookingItem>("/bookings", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  cancelBooking(bookingId: string): Promise<RoomBookingItem> {
    return apiRequest<RoomBookingItem>(`/bookings/${bookingId}/cancel`, {
      method: "POST",
    });
  },

  // Audit Logs
  getAuditLogs(
    limitOrQuery: number | AuditLogQuery = 20,
    offsetArg = 0,
  ): Promise<AuditLogListResponse> {
    const params = new URLSearchParams();
    if (typeof limitOrQuery === "number") {
      params.set("limit", String(limitOrQuery));
      params.set("offset", String(offsetArg));
    } else {
      params.set("limit", String(limitOrQuery.limit ?? 20));
      params.set("offset", String(limitOrQuery.offset ?? 0));
      if (limitOrQuery.action) params.set("action", limitOrQuery.action);
      if (limitOrQuery.entity_type) params.set("entity_type", limitOrQuery.entity_type);
      if (limitOrQuery.actor_id) params.set("actor_id", limitOrQuery.actor_id);
    }
    return apiRequest<AuditLogListResponse>(`/audit-logs?${params.toString()}`);
  },
};
