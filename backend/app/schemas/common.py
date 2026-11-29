import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel

_EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


def validate_and_normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 255 or not _EMAIL_REGEX.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


NormalizedEmail = Annotated[str, AfterValidator(validate_and_normalize_email)]


class HealthResponse(BaseModel):
    status: str
    database: str


class MessageResponse(BaseModel):
    message: str
