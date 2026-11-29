from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_metadata, get_current_user, require_roles
from app.models.booking import BookingStatus
from app.models.user import User, UserRole
from app.schemas.booking import (
    MeetingRoomCreate,
    MeetingRoomResponse,
    MeetingRoomUpdate,
    RoomBookingCreate,
    RoomBookingResponse,
)
from app.services import booking_service

router = APIRouter(tags=["Meeting Rooms & Bookings"])


@router.get("/rooms", response_model=list[MeetingRoomResponse], status_code=status.HTTP_200_OK)
def list_rooms(
    include_inactive: bool = Query(default=False),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MeetingRoomResponse]:
    rooms = booking_service.list_rooms(db, include_inactive=include_inactive)
    return [MeetingRoomResponse.model_validate(r) for r in rooms]


@router.post("/rooms", response_model=MeetingRoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: MeetingRoomCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MeetingRoomResponse:
    ip_address, user_agent = get_client_metadata(request)
    room = booking_service.create_room(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return MeetingRoomResponse.model_validate(room)


@router.patch(
    "/rooms/{room_id}",
    response_model=MeetingRoomResponse,
    status_code=status.HTTP_200_OK,
)
def update_room(
    room_id: UUID,
    payload: MeetingRoomUpdate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MeetingRoomResponse:
    ip_address, user_agent = get_client_metadata(request)
    room = booking_service.update_room(
        db,
        current_user,
        room_id,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return MeetingRoomResponse.model_validate(room)


@router.get("/bookings", response_model=list[RoomBookingResponse], status_code=status.HTTP_200_OK)
def list_bookings(
    room_id: UUID | None = Query(default=None),
    booking_date: date | None = Query(default=None, alias="date"),
    booking_status: BookingStatus | None = Query(default=None, alias="status"),
    mine: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoomBookingResponse]:
    bookings = booking_service.list_bookings(
        db,
        current_user,
        room_id=room_id,
        booking_date=booking_date,
        booking_status=booking_status,
        mine=mine,
    )
    return [RoomBookingResponse.model_validate(b) for b in bookings]


@router.post("/bookings", response_model=RoomBookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: RoomBookingCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomBookingResponse:
    ip_address, user_agent = get_client_metadata(request)
    booking = booking_service.create_booking(
        db,
        current_user,
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return RoomBookingResponse.model_validate(booking)


@router.post(
    "/bookings/{booking_id}/cancel",
    response_model=RoomBookingResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_booking(
    booking_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomBookingResponse:
    ip_address, user_agent = get_client_metadata(request)
    booking = booking_service.cancel_booking(
        db,
        current_user,
        booking_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return RoomBookingResponse.model_validate(booking)
