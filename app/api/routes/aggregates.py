import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session
from geoalchemy2.functions import ST_Intersects, ST_MakeEnvelope, ST_AsGeoJSON

from app.api.deps import resolve_day, resolve_period
from app.core.database import get_db
from app.models.traffic import Link, SpeedRecord
from app.schemas.traffic import LinkAggregate, LinkDetail, SpatialLink, SpatialFilterRequest

DEFAULT_LIMIT = 100
MAX_LIMIT = 1000

# Router for fetching data/metadata
router = APIRouter(prefix="/aggregates", tags=["aggregates"])


@router.get(
    "/",
    response_model=List[LinkAggregate],
    summary="Aggregated average speed per link for a given day and time period",
)
def get_aggregates(
    day: str = Query(..., description="Day of week, e.g. 'Monday'"),
    period: str = Query(..., description="Time period name, e.g. 'AM Peak'"),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Max results to return"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db),
):
    day_int = resolve_day(day)
    period_int = resolve_period(period)

    rows = (
        db.query(
            SpeedRecord.link_id,
            Link.road_name,
            Link.geom,
            func.avg(SpeedRecord.average_speed).label("average_speed"),
            func.count(SpeedRecord.id).label("record_count"),
        )
        .join(Link, Link.link_id == SpeedRecord.link_id)
        .filter(SpeedRecord.day_of_week == day_int, SpeedRecord.period == period_int)
        .group_by(SpeedRecord.link_id, Link.road_name, Link.geom)
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [
        LinkAggregate(
            link_id=r.link_id,
            road_name=r.road_name,
            average_speed=round(r.average_speed, 2),
            record_count=r.record_count,
            geometry=json.loads(db.scalar(ST_AsGeoJSON(r.geom))) if r.geom is not None else None,
        )
        for r in rows
    ]


@router.get(
    "/{link_id}",
    response_model=LinkDetail,
    summary="Speed and metadata for a single road segment",
)
def get_aggregate_by_link(
    link_id: int,
    day: str = Query(..., description="Day of week, e.g. 'Monday'"),
    period: str = Query(..., description="Time period name, e.g. 'AM Peak'"),
    db: Session = Depends(get_db),
):
    day_int = resolve_day(day)
    period_int = resolve_period(period)

    link = db.query(Link).filter(Link.link_id == link_id).first()
    if not link:
        raise HTTPException(status_code=404, detail=f"Link {link_id} not found")

    agg = (
        db.query(
            func.avg(SpeedRecord.average_speed).label("average_speed"),
            func.avg(SpeedRecord.freeflow).label("freeflow"),
            func.count(SpeedRecord.id).label("record_count"),
        )
        .filter(
            SpeedRecord.link_id == link_id,
            SpeedRecord.day_of_week == day_int,
            SpeedRecord.period == period_int,
        )
        .one()
    )

    return LinkDetail(
        link_id=link.link_id,
        road_name=link.road_name,
        length=link._length,
        usdk_speed_category=link.usdk_speed_category,
        funclass_id=link.funclass_id,
        speedcat=link.speedcat,
        average_speed=round(agg.average_speed, 2) if agg.average_speed is not None else None,
        freeflow=round(agg.freeflow, 2) if agg.freeflow is not None else None,
        record_count=agg.record_count,
    )


@router.post(
    "/spatial_filter/",
    response_model=List[SpatialLink],
    summary="Road segments intersecting a bounding box for the given day and period",
)
def spatial_filter(
    body: SpatialFilterRequest,
    db: Session = Depends(get_db),
):
    day_int = resolve_day(body.day)
    period_int = resolve_period(body.period)

    min_lon, min_lat, max_lon, max_lat = body.bbox
    envelope = ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326)

    rows = (
        db.query(
            SpeedRecord.link_id,
            Link.road_name,
            Link.geom,
            func.avg(SpeedRecord.average_speed).label("average_speed"),
            func.count(SpeedRecord.id).label("record_count"),
        )
        .join(Link, Link.link_id == SpeedRecord.link_id)
        .filter(
            SpeedRecord.day_of_week == day_int,
            SpeedRecord.period == period_int,
            ST_Intersects(Link.geom, envelope),
        )
        .group_by(SpeedRecord.link_id, Link.road_name, Link.geom)
        .limit(body.limit)
        .offset(body.offset)
        .all()
    )

    return [
        SpatialLink(
            link_id=r.link_id,
            road_name=r.road_name,
            average_speed=round(r.average_speed, 2),
            record_count=r.record_count,
            geometry=json.loads(db.scalar(ST_AsGeoJSON(r.geom))) if r.geom is not None else None,
        )
        for r in rows
    ]
