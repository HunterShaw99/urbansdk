from typing import Any, Dict, List, Optional
from pydantic import BaseModel, field_validator



DAY_NAME_TO_INT = {
    "sunday": 1,
    "monday": 2,
    "tuesday": 3,
    "wednesday": 4,
    "thursday": 5,
    "friday": 6,
    "saturday": 7,
}

PERIOD_NAME_TO_INT = {
    "overnight": 1,
    "early morning": 2,
    "am peak": 3,
    "midday": 4,
    "early afternoon": 5,
    "pm peak": 6,
    "evening": 7,
}



class SpatialFilterRequest(BaseModel):
    day: str
    period: str
    bbox: List[float]  # [min_lon, min_lat, max_lon, max_lat]
    limit: int = 100
    offset: int = 0

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, v):
        if len(v) != 4:
            raise ValueError("bbox must have exactly 4 values: [min_lon, min_lat, max_lon, max_lat]")
        min_lon, min_lat, max_lon, max_lat = v
        if min_lon >= max_lon:
            raise ValueError("bbox min_lon must be less than max_lon")
        if min_lat >= max_lat:
            raise ValueError("bbox min_lat must be less than max_lat")
        return v


class LinkAggregate(BaseModel):
    link_id: int
    road_name: Optional[str]
    average_speed: float
    record_count: int
    geometry: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


class LinkDetail(BaseModel):
    link_id: int
    road_name: Optional[str]
    length: Optional[float]
    usdk_speed_category: Optional[int]
    funclass_id: Optional[int]
    speedcat: Optional[int]
    average_speed: Optional[float]
    freeflow: Optional[float]
    record_count: int

    model_config = {"from_attributes": True}


class SlowLink(BaseModel):
    link_id: int
    road_name: Optional[str]
    average_speed: float
    slow_days: int

    model_config = {"from_attributes": True}


class SpatialLink(BaseModel):
    link_id: int
    road_name: Optional[str]
    average_speed: float
    record_count: int
    geometry: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}
