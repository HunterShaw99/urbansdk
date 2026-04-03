import re

from fastapi import HTTPException

from app.schemas.traffic import DAY_NAME_TO_INT, PERIOD_NAME_TO_INT


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


def resolve_day(day: str) -> int:
    key = _normalize(day)
    if key not in DAY_NAME_TO_INT:
        valid = ", ".join(k.title() for k in DAY_NAME_TO_INT)
        raise HTTPException(status_code=400, detail=f"Invalid day '{day}'. Valid values: {valid}")
    return DAY_NAME_TO_INT[key]


def resolve_period(period: str) -> int:
    key = _normalize(period)
    if key not in PERIOD_NAME_TO_INT:
        valid = ", ".join(k.title() for k in PERIOD_NAME_TO_INT)
        raise HTTPException(status_code=400, detail=f"Invalid period '{period}'. Valid values: {valid}")
    return PERIOD_NAME_TO_INT[key]
