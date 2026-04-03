from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import resolve_period
from app.core.database import get_db
from app.models.traffic import Link, SpeedRecord
from app.schemas.traffic import SlowLink

DEFAULT_LIMIT = 100
MAX_LIMIT = 1000

# Router for analysis on data
router = APIRouter(prefix="/patterns", tags=["patterns"])


@router.get(
    "/slow_links/",
    response_model=List[SlowLink],
    summary="Links with average speed below threshold for at least min_days distinct days in the week",
)
def get_slow_links(
    period: str = Query(..., description="Time period name, e.g. 'PM Peak'"),
    threshold: float = Query(..., description="Speed threshold (mph)"),
    min_days: int = Query(..., description="Minimum number of distinct days below threshold"),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Max results to return"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db),
):
    period_int = resolve_period(period)

    # Per-(link, day) average speed for this period
    daily_avg = (
        db.query(
            SpeedRecord.link_id,
            SpeedRecord.day_of_week,
            func.avg(SpeedRecord.average_speed).label("daily_avg_speed"),
        )
        .filter(SpeedRecord.period == period_int)
        .group_by(SpeedRecord.link_id, SpeedRecord.day_of_week)
        .subquery()
    )

    # Count days below threshold per link; keep only those meeting min_days
    slow_days_sq = (
        db.query(
            daily_avg.c.link_id,
            func.count(daily_avg.c.day_of_week).label("slow_days"),
            func.avg(daily_avg.c.daily_avg_speed).label("average_speed"),
        )
        .filter(daily_avg.c.daily_avg_speed < threshold)
        .group_by(daily_avg.c.link_id)
        .having(func.count(daily_avg.c.day_of_week) >= min_days)
        .subquery()
    )

    rows = (
        db.query(
            slow_days_sq.c.link_id,
            Link.road_name,
            slow_days_sq.c.average_speed,
            slow_days_sq.c.slow_days,
        )
        .join(Link, Link.link_id == slow_days_sq.c.link_id)
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [
        SlowLink(
            link_id=r.link_id,
            road_name=r.road_name,
            average_speed=round(r.average_speed, 2),
            slow_days=r.slow_days,
        )
        for r in rows
    ]
