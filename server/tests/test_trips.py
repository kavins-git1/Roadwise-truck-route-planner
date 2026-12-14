from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from server.geometry import at_mile, checkpoint_miles, decode_polyline, make_route
from server.providers import forecast_at, truck_routes
from server.trips import plan_trip


class RouteTests(SimpleTestCase):
    def test_sampling_includes_endpoints_exactly_once(self):
        self.assertEqual(checkpoint_miles(5, 25), [0, 5])
        self.assertEqual(checkpoint_miles(75, 25), [0, 25, 50, 75])
        self.assertEqual(checkpoint_miles(75.5, 25), [0, 25, 50, 75, 75.5])

    def test_checkpoint_time_uses_provider_maneuvers(self):
        path = make_route([(30, -100), (30, -99), (30, -98)], 100, 2000, [
            {"begin_shape_index": 0, "end_shape_index": 1, "time": 1600},
            {"begin_shape_index": 1, "end_shape_index": 2, "time": 400},
        ])
        self.assertAlmostEqual(at_mile(path, 25)[1], 800)
        self.assertAlmostEqual(at_mile(path, 75)[1], 1800)
        self.assertEqual(at_mile(path, 100)[1], 2000)

    def test_forecast_uses_instant_wind_and_preceding_hour_precipitation(self):
        start = datetime(2026, 1, 1, tzinfo=UTC)
        timestamp = int(start.timestamp())
        series = {timestamp: (10, 0, 0, 0), timestamp + 3600: (50, 12.7, 12.7, 2.54)}
        self.assertEqual(forecast_at(series, start), (10, 0, 0))
        self.assertEqual(forecast_at(series, start + timedelta(minutes=30)), (30, 1, 1))
        self.assertEqual(forecast_at(series, start + timedelta(hours=2)), (None, None, None))

    @patch("server.providers.get_json")
    def test_valhalla_alternatives_and_polyline(self, get_json):
        cache.clear()
        encoded = "??_ibE?_ibE?"
        self.assertEqual(decode_polyline(encoded), [[0, 0], [.1, 0], [.2, 0]])
        trip = {
            "summary": {"length": 20, "time": 450},
            "legs": [{"shape": encoded, "maneuvers": []}],
        }
        get_json.return_value = {"trip": trip, "alternates": [{"trip": trip}]}
        result = truck_routes({"lat": 0, "lon": 0}, {"lat": .2, "lon": 0})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].seconds[-1], 450)
        self.assertIn('"costing":"truck"', get_json.call_args.args[1]["json"])
        self.assertIn('"alternates":2', get_json.call_args.args[1]["json"])

    @patch("server.providers.get_json")
    def test_detours_and_provider_failure(self, get_json):
        def response(shape):
            return {"trip": {
                "summary": {"length": 20, "time": 450},
                "legs": [{"shape": shape}],
            }}

        origin = {"lat": 0, "lon": 0}
        destination = {"lat": .2, "lon": 0}
        direct = response("??_ibE?_ibE?")
        east = response("??_ibE_pR_ibE~oR")
        west = response("??_ibE~oR_ibE_pR")
        cache.clear()
        get_json.side_effect = [direct, east, west]
        self.assertEqual(len(truck_routes(origin, destination)), 3)
        self.assertIn("exclude_polygons", get_json.call_args.args[1]["json"])
        cache.clear()
        get_json.side_effect = [direct, TimeoutError()]
        self.assertEqual(len(truck_routes(origin, destination)), 1)

    @patch("server.trips.weather_series", return_value={})
    @patch("server.trips.truck_routes")
    @patch("server.trips.geocode")
    def test_missing_live_forecast_keeps_route_visible_without_recommendation(self, geocode, routes, weather):
        geocode.side_effect = [
            {"lat": 30, "lon": -100, "name": "Origin"},
            {"lat": 30, "lon": -99, "name": "Destination"},
        ]
        routes.return_value = [make_route([(30, -100), (30, -99)], 50, 3600)]
        now = datetime(2026, 1, 1, 12, tzinfo=UTC)
        result = plan_trip("Origin", "Destination", now, 2, 25, now)
        self.assertIsNone(result["recommended"])
        self.assertEqual(result["routes"][0]["risk_miles"]["unknown"], 50)
        self.assertEqual(result["routes"][0]["checkpoints"][1]["eta"], "2026-01-01T12:30:00+00:00")


class TripApiTests(SimpleTestCase):
    def test_example_returns_three_routes_and_complete_hour_frames(self):
        response = self.client.post("/api/trips/", {"mode": "demo", "load": 38_000, "spacing": 25}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["mode"], "demo")
        self.assertEqual(len(data["routes"]), 3)
        self.assertIsNotNone(data["recommended"])
        for route in data["routes"]:
            self.assertAlmostEqual(sum(route["risk_miles"].values()), route["miles"])
            self.assertEqual(len(route["segments"]), len(route["checkpoints"]))
            self.assertEqual(len(route["checkpoints"][0]["forecast"]), 49)
            self.assertEqual(route["checkpoints"][-1]["eta"], route["arrival"])

    def test_api_rejects_non_json_and_bad_values(self):
        url = "/api/trips/"
        self.assertEqual(self.client.post(url, {}).status_code, 415)
        for fields in [{"load": True}, {"spacing": 15}, {"departure": "2026-04-01T00:00:00"}]:
            body = {"mode": "demo", "load": 0, "spacing": 25, **fields}
            with self.subTest(body=body):
                self.assertEqual(self.client.post(url, body, content_type="application/json").status_code, 400)
