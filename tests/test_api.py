"""
Comprehensive test suite for the Urban Traffic FastAPI service.

Covers all four required endpoints with happy-path, edge-case, and
validation/error scenarios.
"""

import pytest
import requests

BASE_URL = "http://localhost:8000"

def get(path, params=None):
    return requests.get(f"{BASE_URL}{path}", params=params)

def post(path, json=None):
    return requests.post(f"{BASE_URL}{path}", json=json)


class TestGetAggregates:

    def test_happy_path_monday_am_peak(self):
        r = get("/aggregates/", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        if data:
            item = data[0]
            assert "link_id" in item
            assert "average_speed" in item
            assert "record_count" in item
            assert item["record_count"] > 0
            assert item["average_speed"] >= 0

    def test_all_valid_days(self):
        days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        for day in days:
            r = get("/aggregates/", {"day": day, "period": "Midday"})
            assert r.status_code == 200, f"Failed for day: {day}"

    def test_all_valid_periods(self):
        periods = [
            "Overnight", "Early Morning", "AM Peak",
            "Midday", "Early Afternoon", "PM Peak", "Evening"
        ]
        for period in periods:
            r = get("/aggregates/", {"day": "Wednesday", "period": period})
            assert r.status_code == 200, f"Failed for period: {period}"

    def test_case_insensitive_day(self):
        r1 = get("/aggregates/", {"day": "monday", "period": "AM Peak"})
        r2 = get("/aggregates/", {"day": "MONDAY", "period": "AM Peak"})
        r3 = get("/aggregates/", {"day": "Monday", "period": "AM Peak"})
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 200

    def test_case_insensitive_period(self):
        r1 = get("/aggregates/", {"day": "Monday", "period": "am peak"})
        r2 = get("/aggregates/", {"day": "Monday", "period": "AM PEAK"})
        assert r1.status_code == 200
        assert r2.status_code == 200

    def test_invalid_day_returns_400(self):
        r = get("/aggregates/", {"day": "Funday", "period": "AM Peak"})
        assert r.status_code == 400
        assert "Invalid day" in r.json()["detail"]

    def test_invalid_period_returns_400(self):
        r = get("/aggregates/", {"day": "Monday", "period": "Rush Hour"})
        assert r.status_code == 400
        assert "Invalid period" in r.json()["detail"]

    def test_missing_day_returns_422(self):
        r = get("/aggregates/", {"period": "AM Peak"})
        assert r.status_code == 422

    def test_missing_period_returns_422(self):
        r = get("/aggregates/", {"day": "Monday"})
        assert r.status_code == 422

    def test_missing_both_params_returns_422(self):
        r = get("/aggregates/")
        assert r.status_code == 422

    def test_geometry_is_geojson_when_present(self):
        r = get("/aggregates/", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 200
        for item in r.json():
            if item.get("geometry") is not None:
                assert "type" in item["geometry"]
                assert "coordinates" in item["geometry"]

    def test_pagination_limit(self):
        r = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "limit": 5})
        assert r.status_code == 200
        assert len(r.json()) <= 5

    def test_pagination_offset(self):
        r1 = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "limit": 10, "offset": 0})
        r2 = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "limit": 10, "offset": 5})
        assert r1.status_code == 200
        assert r2.status_code == 200
        # Results should differ (assuming enough data)
        ids1 = [x["link_id"] for x in r1.json()]
        ids2 = [x["link_id"] for x in r2.json()]
        if ids1 and ids2:
            assert ids1 != ids2

    def test_limit_exceeding_max_returns_422(self):
        r = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "limit": 9999})
        assert r.status_code == 422

    def test_negative_offset_returns_422(self):
        r = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "offset": -1})
        assert r.status_code == 422

    def test_extra_whitespace_in_period(self):
        # "AM  Peak" with double space — normalize should handle it
        r = get("/aggregates/", {"day": "Monday", "period": "AM  Peak"})
        assert r.status_code == 200

    def test_empty_string_day_returns_400(self):
        r = get("/aggregates/", {"day": "", "period": "AM Peak"})
        assert r.status_code == 400

    def test_empty_string_period_returns_400(self):
        r = get("/aggregates/", {"day": "Monday", "period": ""})
        assert r.status_code == 400


def _get_valid_link_id():
    """Return the first link_id that exists in Monday AM Peak data."""
    r = get("/aggregates/", {"day": "Monday", "period": "AM Peak", "limit": 1})
    data = r.json()
    if data:
        return data[0]["link_id"]
    return None


class TestGetAggregateByLink:

    def test_happy_path(self):
        link_id = _get_valid_link_id()
        if link_id is None:
            pytest.skip("No data available for Monday AM Peak")
        r = get(f"/aggregates/{link_id}", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 200
        data = r.json()
        assert data["link_id"] == link_id
        assert "road_name" in data
        assert "average_speed" in data
        assert "record_count" in data
        assert "length" in data
        assert "freeflow" in data

    def test_nonexistent_link_returns_404(self):
        r = get("/aggregates/999999999", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 404

    def test_invalid_day_returns_400(self):
        link_id = _get_valid_link_id()
        if link_id is None:
            pytest.skip("No data available")
        r = get(f"/aggregates/{link_id}", {"day": "Blursday", "period": "AM Peak"})
        assert r.status_code == 400

    def test_invalid_period_returns_400(self):
        link_id = _get_valid_link_id()
        if link_id is None:
            pytest.skip("No data available")
        r = get(f"/aggregates/{link_id}", {"day": "Monday", "period": "Night Rush"})
        assert r.status_code == 400

    def test_missing_query_params_returns_422(self):
        r = get("/aggregates/1")
        assert r.status_code == 422

    def test_non_integer_link_id_returns_422(self):
        r = get("/aggregates/abc", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 422

    def test_zero_link_id_returns_404(self):
        r = get("/aggregates/0", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 404

    def test_negative_link_id_returns_404(self):
        r = get("/aggregates/-1", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 404

    def test_link_with_no_speed_records_for_period(self):
        """A link exists in DB but has no speed records for this day/period — average_speed should be null."""
        link_id = _get_valid_link_id()
        if link_id is None:
            pytest.skip("No data available")
        # Overnight is least likely to have data for every link
        r = get(f"/aggregates/{link_id}", {"day": "Sunday", "period": "Overnight"})
        # Must not crash — either 200 with null speed or 404
        assert r.status_code in (200, 404)
        if r.status_code == 200:
            data = r.json()
            # average_speed may be None when no records found
            assert "record_count" in data

    def test_response_schema(self):
        link_id = _get_valid_link_id()
        if link_id is None:
            pytest.skip("No data available")
        r = get(f"/aggregates/{link_id}", {"day": "Monday", "period": "AM Peak"})
        assert r.status_code == 200
        data = r.json()
        expected_keys = {"link_id", "road_name", "length", "usdk_speed_category",
                         "funclass_id", "speedcat", "average_speed", "freeflow", "record_count"}
        assert expected_keys.issubset(data.keys())


class TestSlowLinks:

    def test_happy_path(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 60, "min_days": 1})
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        for item in data:
            assert "link_id" in item
            assert "average_speed" in item
            assert "slow_days" in item
            assert item["average_speed"] < 60
            assert item["slow_days"] >= 1

    def test_high_threshold_returns_more_links(self):
        r_low = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 10, "min_days": 1})
        r_high = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 100, "min_days": 1})
        assert r_low.status_code == 200
        assert r_high.status_code == 200
        assert len(r_high.json()) >= len(r_low.json())

    def test_min_days_7_stricter_than_1(self):
        r1 = get("/patterns/slow_links/", {"period": "PM Peak", "threshold": 50, "min_days": 1})
        r7 = get("/patterns/slow_links/", {"period": "PM Peak", "threshold": 50, "min_days": 7})
        assert r1.status_code == 200
        assert r7.status_code == 200
        assert len(r7.json()) <= len(r1.json())

    def test_min_days_0_returns_422_or_all_links(self):
        # min_days = 0 is technically valid SQL but semantically odd; API should handle it
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 60, "min_days": 0})
        # Accept either: server allows it (200) or rejects it (422)
        assert r.status_code in (200, 422)

    def test_impossible_threshold_returns_empty(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 0.001, "min_days": 1})
        assert r.status_code == 200
        assert r.json() == []

    def test_invalid_period_returns_400(self):
        r = get("/patterns/slow_links/", {"period": "Lunch Break", "threshold": 30, "min_days": 1})
        assert r.status_code == 400

    def test_missing_period_returns_422(self):
        r = get("/patterns/slow_links/", {"threshold": 30, "min_days": 1})
        assert r.status_code == 422

    def test_missing_threshold_returns_422(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "min_days": 1})
        assert r.status_code == 422

    def test_missing_min_days_returns_422(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 30})
        assert r.status_code == 422

    def test_negative_threshold(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": -5, "min_days": 1})
        # Negative threshold: no link can be below it → empty list, not an error
        assert r.status_code == 200
        assert r.json() == []

    def test_slow_days_gte_min_days(self):
        r = get("/patterns/slow_links/", {"period": "PM Peak", "threshold": 50, "min_days": 2})
        assert r.status_code == 200
        for item in r.json():
            assert item["slow_days"] >= 2

    def test_all_valid_periods(self):
        periods = [
            "Overnight", "Early Morning", "AM Peak",
            "Midday", "Early Afternoon", "PM Peak", "Evening"
        ]
        for period in periods:
            r = get("/patterns/slow_links/", {"period": period, "threshold": 60, "min_days": 1})
            assert r.status_code == 200, f"Failed for period: {period}"

    def test_pagination(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 60, "min_days": 1, "limit": 3})
        assert r.status_code == 200
        assert len(r.json()) <= 3

    def test_float_threshold(self):
        r = get("/patterns/slow_links/", {"period": "AM Peak", "threshold": 25.5, "min_days": 1})
        assert r.status_code == 200

# Jacksonville, FL bounding box
JAX_BBOX = [-81.8, 30.1, -81.6, 30.3]

class TestSpatialFilter:

    def test_happy_path(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Wednesday",
            "period": "AM Peak",
            "bbox": JAX_BBOX,
        })
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        if data:
            item = data[0]
            assert "link_id" in item
            assert "average_speed" in item
            assert "geometry" in item

    def test_geometry_is_geojson(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Wednesday",
            "period": "AM Peak",
            "bbox": JAX_BBOX,
        })
        assert r.status_code == 200
        for item in r.json():
            if item.get("geometry") is not None:
                assert "type" in item["geometry"]
                assert "coordinates" in item["geometry"]

    def test_all_valid_days_and_periods(self):
        days = ["Monday", "Saturday"]
        periods = ["Overnight", "PM Peak"]
        for day in days:
            for period in periods:
                r = post("/aggregates/spatial_filter/", {
                    "day": day, "period": period, "bbox": JAX_BBOX
                })
                assert r.status_code == 200, f"Failed for {day}/{period}"

    def test_tiny_bbox_outside_dataset_returns_empty(self):
        # Bounding box in the middle of the Atlantic Ocean
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday",
            "period": "AM Peak",
            "bbox": [-40.0, 20.0, -39.9, 20.1],
        })
        assert r.status_code == 200
        assert r.json() == []

    def test_invalid_day_returns_400(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Someday", "period": "AM Peak", "bbox": JAX_BBOX
        })
        assert r.status_code == 400

    def test_invalid_period_returns_400(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "Happy Hour", "bbox": JAX_BBOX
        })
        assert r.status_code == 400

    def test_bbox_wrong_length_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.8, 30.1, -81.6]
        })
        assert r.status_code == 422

    def test_bbox_six_values_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.8, 30.1, -81.6, 30.3, 0, 0]
        })
        assert r.status_code == 422

    def test_bbox_min_lon_greater_than_max_lon_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.6, 30.1, -81.8, 30.3]
        })
        assert r.status_code == 422

    def test_bbox_min_lat_greater_than_max_lat_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.8, 30.3, -81.6, 30.1]
        })
        assert r.status_code == 422

    def test_bbox_equal_lon_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.8, 30.1, -81.8, 30.3]
        })
        assert r.status_code == 422

    def test_bbox_equal_lat_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": [-81.8, 30.1, -81.6, 30.1]
        })
        assert r.status_code == 422

    def test_missing_bbox_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak"
        })
        assert r.status_code == 422

    def test_missing_day_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "period": "AM Peak", "bbox": JAX_BBOX
        })
        assert r.status_code == 422

    def test_missing_period_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "bbox": JAX_BBOX
        })
        assert r.status_code == 422

    def test_empty_body_returns_422(self):
        r = post("/aggregates/spatial_filter/", {})
        assert r.status_code == 422

    def test_global_bbox_returns_results(self):
        # Envelope covering the entire globe
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday",
            "period": "AM Peak",
            "bbox": [-180.0, -90.0, 180.0, 90.0],
        })
        assert r.status_code == 200

    def test_pagination_in_body(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday",
            "period": "AM Peak",
            "bbox": JAX_BBOX,
            "limit": 3,
            "offset": 0,
        })
        assert r.status_code == 200
        assert len(r.json()) <= 3

    def test_non_string_day_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": 42, "period": "AM Peak", "bbox": JAX_BBOX
        })
        # FastAPI may coerce int to str; either 200 (if coerced to "42") → 400, or 422
        assert r.status_code in (400, 422)

    def test_bbox_with_non_numeric_values_returns_422(self):
        r = post("/aggregates/spatial_filter/", {
            "day": "Monday", "period": "AM Peak", "bbox": ["a", "b", "c", "d"]
        })
        assert r.status_code == 422
