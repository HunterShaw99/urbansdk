# Urban Traffic Platform

A FastAPI microservice for ingesting, storing, and querying geospatial traffic speed data using PostgreSQL + PostGIS, with a Jupyter Notebook for interactive visualization.

---

## Architecture

![Architecture Diagram](architecture.png)

The platform is organized into four layers:

| Layer            | Components                | Purpose                                                 |
| ---------------- | ------------------------- | ------------------------------------------------------- |
| **Data Sources** | `link_info`, `duval_jan1` | Raw road segment and speed record datasets              |
| **Database**     | PostgreSQL + PostGIS      | Persistent storage with spatial indexing                |
| **API**          | FastAPI + SQLAlchemy      | RESTful endpoints with spatial and temporal aggregation |
| **Client**       | Jupyter Notebook          | Interactive map visualization and tabular analysis      |

### Data Flow

```
link_info / duval_jan1 datasets
        │
        │  ingest (psql / ETL)
        ▼
PostgreSQL + PostGIS
  ├── link_info   (road segments, LINESTRING geometry)
  └── duval_jan1  (speed records, FK → link_id)
        │
        │  SQLAlchemy ORM + GeoAlchemy2
        ▼
FastAPI Service  (app/main.py)
  ├── app/api/deps.py          ← input normalization & validation
  ├── app/api/routes/
  │   ├── aggregates.py        ← /aggregates/* endpoints
  │   └── patterns.py          ← /patterns/* endpoints
  ├── app/models/traffic.py    ← Link, SpeedRecord ORM models
  ├── app/schemas/traffic.py   ← Pydantic request/response models
  └── app/core/database.py     ← engine, session, connection pool
        │
        │  HTTP JSON + GeoJSON
        ▼
Jupyter Notebook  (notebook.ipynb)
  ├── requests   → API calls
  ├── mapboxgl   → LinestringViz colored by average_speed
  └── pandas     → tabular summary & matplotlib charts
```

---

## Tech Stack

| Component       | Technology                   |
| --------------- | ---------------------------- |
| API framework   | FastAPI                      |
| ORM             | SQLAlchemy 2.x + GeoAlchemy2 |
| Database        | PostgreSQL + PostGIS         |
| Data validation | Pydantic v2                  |
| ASGI server     | Uvicorn                      |
| Visualization   | mapboxgl, matplotlib, pandas |

---

## Project Structure

```
urbansdk/
├── run.py                          # Uvicorn entrypoint
├── notebook.ipynb                  # Visualization notebook
├── architecture.png                # Architecture diagram
│
└── app/
    ├── main.py                     # FastAPI app + router registration
    │
    ├── api/
    │   ├── deps.py                 # resolve_day / resolve_period helpers
    │   └── routes/
    │       ├── aggregates.py       # /aggregates/* endpoints
    │       └── patterns.py        # /patterns/* endpoints
    │
    ├── core/
    │   └── database.py             # Engine, SessionLocal, Base, get_db
    │
    ├── models/
    │   └── traffic.py              # Link (link_info), SpeedRecord (duval_jan1)
    │
    └── schemas/
        └── traffic.py              # Pydantic schemas + day/period lookup tables
```

---

## Setup & Installation

### Prerequisites

- Python 3.10+
- PostgreSQL with PostGIS extension

### Restore the database

A compressed dump of the `link_info` and `duval_jan1` tables is included at `db/urbansdk.dump`.

```bash
createdb urbansdk
psql -d urbansdk -c "CREATE EXTENSION IF NOT EXISTS postgis;"
pg_restore -d urbansdk db/urbansdk.dump
```

If your PostgreSQL user differs from the dump owner, add `-U <your_user>` to both commands.

### Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn sqlalchemy geoalchemy2 psycopg2-binary \
            requests pandas mapboxgl shapely matplotlib jupyter
```

### Configure the database connection

By default the app connects via Unix socket to the local `urbansdk` database:

```
postgresql+psycopg2://shaw@/urbansdk?host=/var/run/postgresql
```

Override by setting the `DATABASE_URL` environment variable:

```bash
export DATABASE_URL="postgresql+psycopg2://user:password@host/urbansdk"
```

### Database indexes

These indexes are required for acceptable query performance. Run once after the database is populated:

```sql
-- Covers all aggregate endpoint WHERE clauses
CREATE INDEX idx_duval_jan1_day_period ON duval_jan1 (day_of_week, period);

-- Covers single-link lookups and joins from duval_jan1
CREATE INDEX idx_link_info_link_id_btree ON link_info (link_id);

-- Spatial index (may already exist)
CREATE INDEX idx_link_info_geom ON link_info USING GIST (geom);
```

---

## Running the Service

```bash
source .venv/bin/activate
python run.py
```

The API will be available at `http://localhost:8000`.  
Interactive docs (Swagger UI): `http://localhost:8000/docs`

---

## API Reference

### Time Periods

| ID  | Name            | Hours         |
| --- | --------------- | ------------- |
| 1   | Overnight       | 00:00 – 03:59 |
| 2   | Early Morning   | 04:00 – 06:59 |
| 3   | AM Peak         | 07:00 – 09:59 |
| 4   | Midday          | 10:00 – 12:59 |
| 5   | Early Afternoon | 13:00 – 15:59 |
| 6   | PM Peak         | 16:00 – 18:59 |
| 7   | Evening         | 19:00 – 23:59 |

Day and period names are **case-insensitive** and **whitespace-normalized** (`"AM  Peak"` and `"am peak"` both resolve correctly).

---

### `GET /aggregates/`

Aggregated average speed per road segment for a given day and time period.

**Query parameters**

| Param    | Type   | Required | Default | Description                 |
| -------- | ------ | -------- | ------- | --------------------------- |
| `day`    | string | yes      | —       | Day of week, e.g. `Monday`  |
| `period` | string | yes      | —       | Period name, e.g. `AM Peak` |
| `limit`  | int    | no       | 100     | Max results (1 – 1000)      |
| `offset` | int    | no       | 0       | Pagination offset           |

**Example**

```bash
curl "http://localhost:8000/aggregates/?day=Monday&period=AM+Peak&limit=5"
```

**Response**

```json
[
  {
    "link_id": 16981048,
    "road_name": "Philips Hwy",
    "average_speed": 45.4,
    "record_count": 3,
    "geometry": {
      "type": "MultiLineString",
      "coordinates": [
        [
          [-81.59791, 30.24124],
          [-81.59801, 30.24135]
        ]
      ]
    }
  }
]
```

---

### `GET /aggregates/{link_id}`

Speed and full metadata for a single road segment.

**Path parameter:** `link_id` — integer link identifier

**Query parameters:** `day`, `period` (same as above)

**Example**

```bash
curl "http://localhost:8000/aggregates/1295292965?day=Monday&period=Midday"
```

**Response**

```json
{
  "link_id": 1295292965,
  "road_name": "Mt Pleasant Rd",
  "length": 0.06275847,
  "usdk_speed_category": 40,
  "funclass_id": 4,
  "speedcat": 4,
  "average_speed": 44.61,
  "freeflow": 44.74,
  "record_count": 3
}
```

---

### `GET /patterns/slow_links/`

Links with average speed below a threshold for at least `min_days` distinct days of the week.

**Query parameters**

| Param       | Type   | Required | Description                            |
| ----------- | ------ | -------- | -------------------------------------- |
| `period`    | string | yes      | Time period name                       |
| `threshold` | float  | yes      | Speed threshold in mph                 |
| `min_days`  | int    | yes      | Minimum number of days below threshold |
| `limit`     | int    | no       | Max results (default 100, max 1000)    |
| `offset`    | int    | no       | Pagination offset                      |

**Example**

```bash
curl "http://localhost:8000/patterns/slow_links/?period=PM+Peak&threshold=35&min_days=1"
```

**Response**

```json
[
  {
    "link_id": 1240632857,
    "road_name": "E 21st St",
    "average_speed": 40.34,
    "slow_days": 1
  }
]
```

---

### `POST /aggregates/spatial_filter/`

Road segments intersecting a bounding box for a given day and period.

**Request body**

```json
{
  "day": "Wednesday",
  "period": "AM Peak",
  "bbox": [-81.8, 30.1, -81.6, 30.3],
  "limit": 100,
  "offset": 0
}
```

| Field    | Type     | Required | Description                                                        |
| -------- | -------- | -------- | ------------------------------------------------------------------ |
| `day`    | string   | yes      | Day of week                                                        |
| `period` | string   | yes      | Time period name                                                   |
| `bbox`   | float[4] | yes      | `[min_lon, min_lat, max_lon, max_lat]` — min must be less than max |
| `limit`  | int      | no       | Max results (default 100, max 1000)                                |
| `offset` | int      | no       | Pagination offset                                                  |

**Example**

```bash
curl -X POST "http://localhost:8000/aggregates/spatial_filter/" \
  -H "Content-Type: application/json" \
  -d '{"day":"Monday","period":"AM Peak","bbox":[-81.75,30.20,-81.55,30.40]}'
```

**Response** — same schema as `GET /aggregates/`, including `geometry`.

---

## Error Responses

| Status | Cause                                                           |
| ------ | --------------------------------------------------------------- |
| 400    | Invalid `day` or `period` name — response includes valid values |
| 404    | `link_id` not found in `link_info`                              |
| 422    | Missing required parameter, wrong type, or invalid `bbox`       |

---

## Database Schema

### `link_info`

| Column                | Type           | Description                               |
| --------------------- | -------------- | ----------------------------------------- |
| `id`                  | integer PK     | Internal row ID                           |
| `link_id`             | integer        | Road segment identifier (unique, indexed) |
| `road_name`           | varchar(50)    | Human-readable road name                  |
| `_length`             | real           | Segment length                            |
| `usdk_speed_category` | integer        | Speed category code                       |
| `funclass_id`         | integer        | Functional class                          |
| `speedcat`            | integer        | Speed category                            |
| `geom`                | geometry(4326) | MultiLineString road geometry             |

### `duval_jan1`

| Column          | Type       | Description                          |
| --------------- | ---------- | ------------------------------------ |
| `id`            | integer PK | Internal row ID                      |
| `link_id`       | integer FK | References `link_info.link_id`       |
| `date_time`     | varchar    | ISO 8601 timestamp string            |
| `average_speed` | real       | Average speed (mph)                  |
| `freeflow`      | real       | Free-flow speed (mph)                |
| `day_of_week`   | integer    | 1=Sunday … 7=Saturday                |
| `period`        | integer    | 1–7 matching time period table above |
| `confidence`    | integer    | Data confidence score                |
| `count`         | integer    | Number of observations               |

---

## Jupyter Notebook

Open `notebook.ipynb` in Jupyter and set your Mapbox token in the **Setup** cell:

```python
MAPBOX_TOKEN = "pk.your_token_here"
```

Then run all cells. The notebook:

1. Fetches 1000 road segments from `GET /aggregates/`
2. Renders an interactive `LinestringViz` map colored red → yellow → green by speed
3. Queries `POST /aggregates/spatial_filter/` for a sub-region map
4. Queries `GET /patterns/slow_links/` for congestion analysis
5. Produces a speed distribution histogram and slowest-roads bar chart

```bash
source .venv/bin/activate
jupyter notebook
```
