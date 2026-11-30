from fastapi import APIRouter

from app.api.v1 import (
    audit_logs,
    auth,
    bookings,
    dashboard,
    departments,
    documents,
    files,
    health,
    leaves,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(users.router)
api_router.include_router(departments.router)
api_router.include_router(documents.router)
api_router.include_router(leaves.router)
api_router.include_router(bookings.router)
api_router.include_router(files.router)
api_router.include_router(audit_logs.router)
