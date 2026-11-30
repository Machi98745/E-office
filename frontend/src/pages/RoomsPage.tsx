import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  Calendar,
  Clock,
  DoorOpen,
  MapPin,
  Plus,
  Users as UsersIcon,
  X,
} from "lucide-react";

import {
  apiClient,
  ApiError,
  type BookingStatus,
  type MeetingRoom,
  type RoomBookingItem,
} from "../api/client";
import { Layout } from "../components/Layout";
import { EmptyState } from "../components/ui/EmptyState";
import { Modal } from "../components/ui/Modal";
import { CardSkeleton, TableSkeleton } from "../components/ui/Skeleton";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useToast } from "../components/ui/ToastProvider";
import { useAuth } from "../context/AuthContext";

function defaultTomorrowDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function RoomsPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [rooms, setRooms] = useState<MeetingRoom[]>([]);
  const [bookings, setBookings] = useState<RoomBookingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  // Filters
  const [roomFilter, setRoomFilter] = useState("");
  const [dateFilter, setDateFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<BookingStatus | "">("");
  const [mineOnly, setMineOnly] = useState(false);

  // Booking Drawer
  const [bookOpen, setBookOpen] = useState(false);
  const [bookRoomId, setBookRoomId] = useState("");
  const [bookTitle, setBookTitle] = useState("");
  const [bookDesc, setBookDesc] = useState("");
  const [bookDate, setBookDate] = useState(defaultTomorrowDate);
  const [bookStart, setBookStart] = useState("10:00");
  const [bookEnd, setBookEnd] = useState("11:00");
  const [bookError, setBookError] = useState<string | null>(null);
  const [submittingBook, setSubmittingBook] = useState(false);

  // Admin Add Room Modal
  const [roomModalOpen, setRoomModalOpen] = useState(false);
  const [newRoomCode, setNewRoomCode] = useState("");
  const [newRoomName, setNewRoomName] = useState("");
  const [newRoomLocation, setNewRoomLocation] = useState("");
  const [newRoomCapacity, setNewRoomCapacity] = useState("10");
  const [newRoomEquipment, setNewRoomEquipment] = useState("Projector, Whiteboard");
  const [submittingRoom, setSubmittingRoom] = useState(false);

  const loadData = useCallback(
    async (manual = false) => {
      if (manual) setRefreshing(true);
      try {
        const [roomsRes, bookingsRes] = await Promise.all([
          apiClient.getRooms(false),
          apiClient.getBookings({
            room_id: roomFilter || undefined,
            date: dateFilter || undefined,
            status: statusFilter,
            mine: mineOnly,
          }),
        ]);
        setRooms(roomsRes);
        setBookings(bookingsRes);
        if (!bookRoomId && roomsRes.length > 0) {
          setBookRoomId(roomsRes[0].id);
        }
        if (manual) toast.success("อัปเดตตารางห้องประชุมแล้ว");
      } catch (err) {
        toast.error(
          "โหลดข้อมูลห้องประชุมไม่สำเร็จ",
          err instanceof Error ? err.message : "กรุณาลองใหม่อีกครั้ง",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [roomFilter, dateFilter, statusFilter, mineOnly, bookRoomId, toast],
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  async function handleCreateBooking(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBookError(null);
    if (!bookRoomId) {
      setBookError("กรุณาเลือกห้องประชุม");
      return;
    }
    const startIso = new Date(`${bookDate}T${bookStart}:00`).toISOString();
    const endIso = new Date(`${bookDate}T${bookEnd}:00`).toISOString();
    if (new Date(endIso) <= new Date(startIso)) {
      setBookError("เวลาสิ้นสุดต้องมากกว่าเวลาเริ่มต้น");
      return;
    }

    setSubmittingBook(true);
    try {
      const created = await apiClient.createBooking({
        room_id: bookRoomId,
        title: bookTitle.trim(),
        description: bookDesc.trim() || null,
        start_time: startIso,
        end_time: endIso,
      });
      toast.success("จองห้องประชุมสำเร็จ", `${created.room?.name ?? ""} — ${created.title}`);
      setBookOpen(false);
      setBookTitle("");
      setBookDesc("");
      await loadData(false);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.status === 409
            ? `เวลาจองชนกัน: ${err.detail}`
            : err.detail
          : "ไม่สามารถจองห้องประชุมได้";
      setBookError(msg);
      toast.error("จองห้องประชุมไม่สำเร็จ", msg);
    } finally {
      setSubmittingBook(false);
    }
  }

  async function handleCancelBooking(booking: RoomBookingItem) {
    try {
      await apiClient.cancelBooking(booking.id);
      toast.info("ยกเลิกการจองเรียบร้อยแล้ว", booking.title);
      await loadData(false);
    } catch (err) {
      toast.error("ยกเลิกการจองไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    }
  }

  async function handleCreateRoom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmittingRoom(true);
    try {
      const created = await apiClient.createRoom({
        code: newRoomCode.trim().toUpperCase(),
        name: newRoomName.trim(),
        location: newRoomLocation.trim() || null,
        capacity: Number(newRoomCapacity) || 6,
        equipment: newRoomEquipment
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      toast.success("เพิ่มห้องประชุมสำเร็จ", `${created.code} — ${created.name}`);
      setRoomModalOpen(false);
      setNewRoomCode("");
      setNewRoomName("");
      setNewRoomLocation("");
      setNewRoomCapacity("10");
      await loadData(false);
    } catch (err) {
      toast.error("เพิ่มห้องประชุมไม่สำเร็จ", err instanceof ApiError ? err.detail : "เกิดข้อผิดพลาด");
    } finally {
      setSubmittingRoom(false);
    }
  }

  const hasFilters = Boolean(roomFilter || dateFilter || statusFilter || mineOnly);

  function clearFilters() {
    setRoomFilter("");
    setDateFilter("");
    setStatusFilter("");
    setMineOnly(false);
  }

  return (
    <Layout onRefresh={() => void loadData(true)} isRefreshing={refreshing}>
      <div className="stack-lg">
        {/* Rooms Directory */}
        <section className="stack-md">
          <div className="section-bar compact">
            <div>
              <h2 className="card-title">ห้องประชุมมหาวิทยาลัย ({rooms.length} ห้อง)</h2>
              <p className="card-subtitle">
                ป้องกันการจองซ้อนทับอัตโนมัติทั้งระดับ API และฐานข้อมูล (btree_gist)
              </p>
            </div>
            <div className="inline-group">
              {user?.role === "ADMIN" && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setRoomModalOpen(true)}
                >
                  <Plus size={16} />
                  <span>เพิ่มห้องประชุม</span>
                </button>
              )}
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  setBookError(null);
                  setBookOpen(true);
                }}
              >
                <Calendar size={16} />
                <span>จองห้องประชุม</span>
              </button>
            </div>
          </div>

          {loading ? (
            <CardSkeleton count={3} />
          ) : (
            <div className="modules-grid">
              {rooms.map((room) => (
                <article key={room.id} className="surface-card module-card">
                  <div className="module-card-top">
                    <span className="dept-chip strong">{room.code}</span>
                    <StatusBadge label={`รองรับ ${room.capacity} คน`} tone="approved" />
                  </div>
                  <h4 className="module-title">{room.name}</h4>
                  <div className="room-meta">
                    <span>
                      <MapPin size={14} /> {room.location ?? "ไม่ระบุสถานที่"}
                    </span>
                    <span>
                      <UsersIcon size={14} /> สูงสุด {room.capacity} ที่นั่ง
                    </span>
                  </div>
                  {room.equipment.length > 0 && (
                    <div className="chip-row">
                      {room.equipment.map((eq) => (
                        <span key={eq} className="dept-chip">
                          {eq}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="module-card-foot">
                    <button
                      type="button"
                      className="btn-link"
                      onClick={() => {
                        setBookRoomId(room.id);
                        setBookError(null);
                        setBookOpen(true);
                      }}
                    >
                      <Clock size={14} />
                      <span>จองห้องนี้</span>
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        {/* Bookings Table */}
        <section className="surface-card">
          <div className="section-bar compact">
            <div>
              <h3 className="card-title">ตารางการจองห้องประชุม ({bookings.length})</h3>
              <p className="card-subtitle">เรียงตามเวลาเริ่มต้นจากเร็วไปช้า</p>
            </div>
          </div>

          <div className="table-toolbar">
            <div className="toolbar-filters">
              <select
                className="select-input"
                aria-label="กรองตามห้องประชุม"
                value={roomFilter}
                onChange={(e) => setRoomFilter(e.target.value)}
              >
                <option value="">ทุกห้องประชุม</option>
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} — {r.name}
                  </option>
                ))}
              </select>

              <input
                type="date"
                className="select-input"
                aria-label="กรองตามวันที่"
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
              />

              <select
                className="select-input"
                aria-label="กรองตามสถานะการจอง"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as BookingStatus | "")}
              >
                <option value="">ทุกสถานะ</option>
                <option value="CONFIRMED">ยืนยันแล้ว (Confirmed)</option>
                <option value="CANCELLED">ยกเลิกแล้ว (Cancelled)</option>
              </select>

              <label className="checkbox-pill">
                <input
                  type="checkbox"
                  checked={mineOnly}
                  onChange={(e) => setMineOnly(e.target.checked)}
                />
                <span>เฉพาะของฉัน</span>
              </label>

              {hasFilters && (
                <button type="button" className="btn btn-ghost" onClick={clearFilters}>
                  <X size={15} />
                  <span>ล้างตัวกรอง</span>
                </button>
              )}
            </div>
          </div>

          {loading ? (
            <TableSkeleton rows={4} columns={6} />
          ) : bookings.length === 0 ? (
            <EmptyState
              icon={<DoorOpen size={24} />}
              title="ไม่พบรายการจองห้องประชุม"
              description={
                hasFilters
                  ? "ลองเปลี่ยนห้อง วันที่ หรือล้างตัวกรอง"
                  : "ยังไม่มีการจองห้องประชุม กดปุ่มจองห้องประชุมเพื่อเริ่มต้น"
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
                    onClick={() => setBookOpen(true)}
                  >
                    <Calendar size={16} />
                    <span>จองห้องประชุม</span>
                  </button>
                )
              }
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ห้องประชุม</th>
                    <th>หัวข้อการประชุม</th>
                    <th>ช่วงเวลา</th>
                    <th>ผู้จอง</th>
                    <th>สถานะ</th>
                    <th className="text-right">จัดการ</th>
                  </tr>
                </thead>
                <tbody>
                  {bookings.map((b) => {
                    const canCancel =
                      b.status === "CONFIRMED" &&
                      user &&
                      (b.booked_by === user.id || user.role === "ADMIN");
                    return (
                      <tr key={b.id}>
                        <td className="nowrap">
                          <span className="dept-chip strong">{b.room?.code ?? "—"}</span>{" "}
                          <span>{b.room?.name ?? ""}</span>
                        </td>
                        <td>
                          <div className="cell-primary">{b.title}</div>
                          {b.description && <div className="cell-secondary">{b.description}</div>}
                        </td>
                        <td className="nowrap">
                          <div>
                            {new Date(b.start_time).toLocaleDateString("th-TH", {
                              day: "2-digit",
                              month: "short",
                              year: "numeric",
                            })}
                          </div>
                          <div className="cell-secondary">
                            {new Date(b.start_time).toLocaleTimeString("th-TH", {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}{" "}
                            –{" "}
                            {new Date(b.end_time).toLocaleTimeString("th-TH", {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </div>
                        </td>
                        <td>{b.booker?.full_name ?? "—"}</td>
                        <td>
                          <StatusBadge
                            label={b.status === "CONFIRMED" ? "ยืนยันแล้ว" : "ยกเลิกแล้ว"}
                            tone={b.status === "CONFIRMED" ? "approved" : "rejected"}
                          />
                        </td>
                        <td className="text-right">
                          {canCancel && (
                            <button
                              type="button"
                              className="btn btn-reject btn-sm"
                              onClick={() => void handleCancelBooking(b)}
                            >
                              ยกเลิกการจอง
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Create Booking Drawer */}
        <Modal
          open={bookOpen}
          onClose={() => setBookOpen(false)}
          variant="drawer"
          title="จองห้องประชุม"
          subtitle="ระบบจะตรวจสอบช่วงเวลาชนกันให้อัตโนมัติก่อนยืนยัน"
        >
          <form className="form-stack" onSubmit={(e) => void handleCreateBooking(e)}>
            {bookError && (
              <div className="alert-banner error" role="alert">
                <AlertCircle size={16} />
                <span>{bookError}</span>
              </div>
            )}

            <label className="field">
              <span>ห้องประชุม</span>
              <select
                required
                value={bookRoomId}
                onChange={(e) => setBookRoomId(e.target.value)}
              >
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} — {r.name} ({r.capacity} ที่นั่ง)
                  </option>
                ))}
              </select>
            </label>

            <label className="field">
              <span>หัวข้อการประชุม</span>
              <input
                type="text"
                required
                placeholder="เช่น ประชุมสรุปผลรายเดือน"
                value={bookTitle}
                onChange={(e) => setBookTitle(e.target.value)}
              />
            </label>

            <label className="field">
              <span>วันที่จอง</span>
              <input
                type="date"
                required
                value={bookDate}
                onChange={(e) => setBookDate(e.target.value)}
              />
            </label>

            <div className="form-grid-2">
              <label className="field">
                <span>เวลาเริ่มต้น</span>
                <input
                  type="time"
                  required
                  value={bookStart}
                  onChange={(e) => setBookStart(e.target.value)}
                />
              </label>

              <label className="field">
                <span>เวลาสิ้นสุด</span>
                <input
                  type="time"
                  required
                  value={bookEnd}
                  onChange={(e) => setBookEnd(e.target.value)}
                />
              </label>
            </div>

            <label className="field">
              <span>รายละเอียดเพิ่มเติม</span>
              <textarea
                className="textarea-input"
                rows={3}
                placeholder="จำนวนผู้เข้าร่วมหรืออุปกรณ์ที่ต้องการ..."
                value={bookDesc}
                onChange={(e) => setBookDesc(e.target.value)}
              />
            </label>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setBookOpen(false)}
              >
                ยกเลิก
              </button>
              <button type="submit" className="btn btn-primary" disabled={submittingBook}>
                {submittingBook ? "กำลังตรวจสอบเวลาว่าง..." : "ยืนยันการจอง"}
              </button>
            </div>
          </form>
        </Modal>

        {/* Admin Create Room Modal */}
        <Modal
          open={roomModalOpen}
          onClose={() => setRoomModalOpen(false)}
          variant="modal"
          title="เพิ่มห้องประชุมใหม่"
          subtitle="สำหรับ Admin เพิ่มห้องประชุมเข้าสู่ระบบ"
        >
          <form className="form-stack" onSubmit={(e) => void handleCreateRoom(e)}>
            <div className="form-grid-2">
              <label className="field">
                <span>รหัสห้อง</span>
                <input
                  type="text"
                  required
                  placeholder="เช่น MR-D"
                  value={newRoomCode}
                  onChange={(e) => setNewRoomCode(e.target.value.toUpperCase())}
                />
              </label>
              <label className="field">
                <span>ความจุ (ที่นั่ง)</span>
                <input
                  type="number"
                  required
                  min={1}
                  max={500}
                  value={newRoomCapacity}
                  onChange={(e) => setNewRoomCapacity(e.target.value)}
                />
              </label>
            </div>
            <label className="field">
              <span>ชื่อห้องประชุม</span>
              <input
                type="text"
                required
                placeholder="เช่น Innovation Lab"
                value={newRoomName}
                onChange={(e) => setNewRoomName(e.target.value)}
              />
            </label>
            <label className="field">
              <span>สถานที่</span>
              <input
                type="text"
                placeholder="เช่น Building 2, Floor 4"
                value={newRoomLocation}
                onChange={(e) => setNewRoomLocation(e.target.value)}
              />
            </label>
            <label className="field">
              <span>อุปกรณ์ (คั่นด้วยเครื่องหมายจุลภาค)</span>
              <input
                type="text"
                value={newRoomEquipment}
                onChange={(e) => setNewRoomEquipment(e.target.value)}
              />
            </label>
            <div className="drawer-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setRoomModalOpen(false)}
              >
                ยกเลิก
              </button>
              <button type="submit" className="btn btn-primary" disabled={submittingRoom}>
                {submittingRoom ? "กำลังบันทึก..." : "บันทึกห้องประชุม"}
              </button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
