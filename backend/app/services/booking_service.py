from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.security import ensure_utc
from app.models.booking import BookingStatus, MeetingRoom, RoomBooking
from app.models.user import User, UserRole
from app.schemas.booking import MeetingRoomCreate, MeetingRoomUpdate, RoomBookingCreate
from app.services.audit_service import record_audit_log


def _booking_query():
    return select(RoomBooking).options(
        selectinload(RoomBooking.room),
        selectinload(RoomBooking.booker).selectinload(User.department),
    )


def _load_booking(db: Session, booking_id: UUID) -> RoomBooking:
    booking = db.execute(
        _booking_query().where(RoomBooking.id == booking_id)
    ).scalar_one_or_none()
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room booking not found",
        )
    return booking


def _room_snapshot(room: MeetingRoom) -> dict:
    return {
        "code": room.code,
        "name": room.name,
        "location": room.location,
        "capacity": room.capacity,
        "equipment": room.equipment,
        "is_active": room.is_active,
    }


def _booking_snapshot(booking: RoomBooking) -> dict:
    return {
        "room_id": booking.room_id,
        "booked_by": booking.booked_by,
        "title": booking.title,
        "start_time": booking.start_time,
        "end_time": booking.end_time,
        "status": booking.status,
    }


def list_rooms(db: Session, *, include_inactive: bool = False) -> list[MeetingRoom]:
    stmt = select(MeetingRoom)
    if not include_inactive:
        stmt = stmt.where(MeetingRoom.is_active.is_(True))
    return list(db.execute(stmt.order_by(MeetingRoom.code.asc())).scalars())


def create_room(
    db: Session,
    current_user: User,
    payload: MeetingRoomCreate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> MeetingRoom:
    existing = db.execute(
        select(MeetingRoom).where(MeetingRoom.code == payload.code)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Meeting room code '{payload.code}' already exists",
        )

    room = MeetingRoom(
        code=payload.code,
        name=payload.name,
        location=payload.location.strip() if payload.location else None,
        capacity=payload.capacity,
        equipment=[item.strip() for item in payload.equipment if item.strip()],
        is_active=payload.is_active,
    )
    db.add(room)
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="ROOM_CREATED",
        entity_type="meeting_room",
        entity_id=room.id,
        new_values=_room_snapshot(room),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(room)
    return room


def update_room(
    db: Session,
    current_user: User,
    room_id: UUID,
    payload: MeetingRoomUpdate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> MeetingRoom:
    room = db.get(MeetingRoom, room_id)
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting room not found",
        )

    updates = payload.model_dump(exclude_unset=True)
    old_snapshot = _room_snapshot(room)

    for field_name, value in updates.items():
        if field_name in {"name", "capacity", "is_active", "equipment"} and value is None:
            continue
        if field_name == "equipment" and isinstance(value, list):
            room.equipment = [str(item).strip() for item in value if str(item).strip()]
        elif field_name == "location" and isinstance(value, str):
            room.location = value.strip() or None
        else:
            setattr(room, field_name, value)

    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        action="ROOM_UPDATED",
        entity_type="meeting_room",
        entity_id=room.id,
        old_values=old_snapshot,
        new_values=_room_snapshot(room),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(room)
    return room


def list_bookings(
    db: Session,
    current_user: User,
    *,
    room_id: UUID | None = None,
    booking_date: date | None = None,
    booking_status: BookingStatus | None = None,
    mine: bool = False,
) -> list[RoomBooking]:
    stmt = _booking_query()
    if room_id is not None:
        stmt = stmt.where(RoomBooking.room_id == room_id)
    if booking_status is not None:
        stmt = stmt.where(RoomBooking.status == booking_status.value)
    if mine:
        stmt = stmt.where(RoomBooking.booked_by == current_user.id)
    if booking_date is not None:
        # Match any booking overlapping the requested calendar date (UTC window with local margin)
        day_start = datetime.combine(booking_date, time.min, tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        stmt = stmt.where(
            RoomBooking.start_time < day_end,
            RoomBooking.end_time > day_start,
        )

    return list(db.execute(stmt.order_by(RoomBooking.start_time.asc())).scalars())


def create_booking(
    db: Session,
    current_user: User,
    payload: RoomBookingCreate,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> RoomBooking:
    start_dt = ensure_utc(payload.start_time)
    end_dt = ensure_utc(payload.end_time)
    if end_dt <= start_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must be after start time",
        )

    room = db.get(MeetingRoom, payload.room_id)
    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting room not found",
        )
    if not room.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected meeting room is currently inactive",
        )

    # Layer 1: Application-level overlap detection
    existing_overlap = db.execute(
        select(RoomBooking).where(
            RoomBooking.room_id == room.id,
            RoomBooking.status == BookingStatus.CONFIRMED.value,
            RoomBooking.start_time < end_dt,
            RoomBooking.end_time > start_dt,
        )
    ).scalar_one_or_none()
    if existing_overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Room '{room.name}' is already booked for an overlapping time slot "
                f"({existing_overlap.title})"
            ),
        )

    booking = RoomBooking(
        room_id=room.id,
        booked_by=current_user.id,
        title=payload.title,
        description=payload.description.strip() if payload.description else None,
        start_time=start_dt,
        end_time=end_dt,
        status=BookingStatus.CONFIRMED.value,
    )
    db.add(booking)

    # Layer 2: Database-level btree_gist exclusion constraint guard
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Room '{room.name}' is already booked for the selected time slot",
        ) from exc

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="BOOKING_CREATED",
        entity_type="room_booking",
        entity_id=booking.id,
        new_values={
            **_booking_snapshot(booking),
            "room_code": room.code,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Room '{room.name}' is already booked for the selected time slot",
        ) from exc

    return _load_booking(db, booking.id)


def cancel_booking(
    db: Session,
    current_user: User,
    booking_id: UUID,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> RoomBooking:
    booking = _load_booking(db, booking_id)
    if booking.booked_by != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the person who booked the room or Admin can cancel this booking",
        )
    if booking.status != BookingStatus.CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking has already been cancelled",
        )

    old_snapshot = _booking_snapshot(booking)
    booking.status = BookingStatus.CANCELLED.value
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        action="BOOKING_CANCELLED",
        entity_type="room_booking",
        entity_id=booking.id,
        old_values=old_snapshot,
        new_values=_booking_snapshot(booking),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return _load_booking(db, booking.id)
