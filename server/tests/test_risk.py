from unittest import TestCase

from server.risk import assess, recommend, summarize


class RiskTests(TestCase):
    def test_wind_ranges_and_fractional_values(self):
        cases = [(24.9, 0), (25, 1), (34.99, 1), (35, 2), (44.99, 2), (45, 3), (54.99, 3), (55, 4)]
        for value, expected in cases:
            with self.subTest(wind=value):
                self.assertEqual(assess(value, 0, 0, 0)[0], expected)

    def test_rain_and_snow_ranges(self):
        for rain, expected in [(0.099, 0), (.10, 1), (.25, 2), (.5, 3), (1, 3), (1.001, 4)]:
            with self.subTest(rain=rain):
                self.assertEqual(assess(0, rain, 0, 0)[0], expected)
        for snow, expected in [(.499, 0), (.5, 1), (1, 2), (2, 3), (3, 3), (3.001, 4)]:
            with self.subTest(snow=snow):
                self.assertEqual(assess(0, 0, snow, 0)[0], expected)

    def test_load_thresholds_are_strict(self):
        self.assertEqual(assess(45, 0, 0, 30_000)[0], 3)
        self.assertEqual(assess(45, 0, 0, 30_001)[0], 4)
        self.assertEqual(assess(35, 0, 0, 40_000)[0], 2)
        self.assertEqual(assess(35, 0, 0, 40_001)[0], 3)
        self.assertEqual(assess(55, 0, 0, 0)[0], 4)

    def test_worst_condition_and_incomplete_readings(self):
        self.assertEqual(assess(26, .9, 1, 0), (3, ["Rain"]))
        self.assertEqual(assess(None, .1, 0, 0)[0], None)
        self.assertEqual(assess(55, None, None, 0)[0], 4)

    def test_short_final_interval_is_distance_weighted(self):
        miles, average = summarize([
            {"mile": 0, "risk": 0}, {"mile": 25, "risk": 2}, {"mile": 30, "risk": 3},
        ])
        self.assertEqual(miles["low"], 12.5)
        self.assertEqual(miles["high"], 15)
        self.assertEqual(miles["severe"], 2.5)
        self.assertEqual(sum(miles.values()), 30)
        self.assertEqual(average, 1.25)

    def test_order_and_exclusions(self):
        def route(identifier, severe=0, high=0, average=0, duration=30, blocked=0, unknown=0):
            return {
                "id": identifier, "risk_miles": {
                    "severe": severe, "high": high, "no_travel": blocked, "unknown": unknown,
                }, "average_risk": average, "duration_seconds": duration,
            }

        cases = [
            (route("winner", severe=1, high=100), route("other", severe=2)),
            (route("winner", high=1, average=2), route("other", high=2)),
            (route("winner", average=.5, duration=200), route("other", average=.6)),
            (route("winner", duration=29), route("other", duration=30)),
            (route("winner", severe=10), route("other", blocked=.1)),
            (route("winner", severe=10), route("other", unknown=.1)),
        ]
        for winner, other in cases:
            with self.subTest(winner=winner, other=other):
                self.assertEqual(recommend([other, winner]), "winner")
        self.assertIsNone(recommend([route("a", blocked=1), route("b", unknown=1)]))
