from sqlalchemy import Column, Integer, String, Float, ForeignKey
from geoalchemy2 import Geometry
from app.core.database import Base


class Link(Base):
    __tablename__ = "link_info"

    id = Column(Integer, primary_key=True)
    link_id = Column(Integer)
    _length = Column("_length", Float)
    road_name = Column(String(50))
    usdk_speed_category = Column(Integer)
    funclass_id = Column(Integer)
    speedcat = Column(Integer)
    volume_value = Column(Integer)
    volume_bin_id = Column(Integer)
    volume_year = Column(Integer)
    volumes_bin_description = Column(String(50))
    geom = Column(Geometry("GEOMETRY", srid=4326))


class SpeedRecord(Base):
    __tablename__ = "duval_jan1"

    id = Column(Integer, primary_key=True)
    link_id = Column(Integer, ForeignKey("link_info.link_id"), index=True)
    date_time = Column(String(50))
    freeflow = Column(Float)
    count = Column(Integer)
    std_dev = Column(Float)
    min = Column(Float)
    max = Column(Float)
    confidence = Column(Integer)
    average_speed = Column(Float)
    average_pct_85 = Column(Float)
    average_pct_95 = Column(Float)
    # day_of_week: 1=Sunday, 2=Monday, 3=Tuesday, 4=Wednesday,
    #              5=Thursday, 6=Friday, 7=Saturday
    day_of_week = Column(Integer)
    # period: 1=Overnight, 2=Early Morning, 3=AM Peak, 4=Midday,
    #         5=Early Afternoon, 6=PM Peak, 7=Evening
    period = Column(Integer)
