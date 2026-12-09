from unittest.mock import patch
from xml.etree import ElementTree

from django.core.cache import cache
from django.test import SimpleTestCase

from .catalog import Place, Station
from .fuel import optimize
from .geometry import nearby_stations
from .providers import PlanningError, Route, road_route


def station(site, price, lon=-100, lat=40):
    return Station(site, f"Station {site}", "Main St", "Sample", "KS", price, lon, lat, "station")


def candidate(mile, price):
    return mile, 0.0, (-100, 40), station(str(mile), price)


class OptimizerTests(SimpleTestCase):
    def test_short_trip_spends_no_money_with_starting_fuel(self):
        self.assertEqual(optimize(350, [], 50), ([], 15))

    def test_cheap_stops_and_partial_purchase(self):
        purchases, ending = optimize(1100, [candidate(280, 4), candidate(450, 3),
                                            candidate(600, 6), candidate(850, 2)], 50)
        self.assertEqual([item.candidate[0] for item in purchases], [450, 850])
        self.assertEqual([item.gallons for item in purchases], [35, 25])
        self.assertEqual(sum(i.cost for i in purchases), 155)
        self.assertAlmostEqual(ending, 0)

    def test_more_expensive_stop_is_required_after_the_cheapest(self):
        purchases, ending = optimize(1200, [candidate(450, 2), candidate(730, 4), candidate(950, 5)], 50)
        self.assertEqual([item.candidate[0] for item in purchases], [450, 730])
        self.assertEqual([item.gallons for item in purchases], [45, 25])
        self.assertAlmostEqual(ending, 0)

    def test_capacity_is_enforced_when_no_station_is_in_reach(self):
        with self.assertRaisesRegex(PlanningError, "No priced fuel station"):
            optimize(900, [candidate(520, 2)], 50)

    def test_empty_tank_can_refuel_at_mile_zero(self):
        purchases, ending = optimize(300, [candidate(0, 3)], 0)
        self.assertEqual([(i.gallons, i.cost) for i in purchases], [(30, 90)])
        self.assertEqual(ending, 0)

    def test_exact_range_and_empty_arrival(self):
        purchases, ending = optimize(1000, [candidate(500, 3)], 50)
        self.assertEqual([(i.gallons, i.cost) for i in purchases], [(50, 150)])
        self.assertEqual(ending, 0)


class GeometryTests(SimpleTestCase):
    def test_project_onto_route_and_exclude_distant_stations(self):
        route = Route(((-101, 40), (-100, 40), (-99, 40)), 100, 3600)
        result = nearby_stations(route, [station("near", 4, -100, 40.02), station("far", 3, -100, 40.3)])
        self.assertEqual([c[3].site_id for c in result], ["near"])
        self.assertAlmostEqual(result[0][0], 50)
        self.assertEqual(result[0][2], (-100, 40))


class RouteApiTests(SimpleTestCase):
    def setUp(self):
        self.addCleanup(cache.clear)

    def test_rejects_invalid_or_missing_inputs(self):
        for payload in ("[]", "{}", '{"start":"a","finish":"b","initial_fuel_gallons":true}',
                        '{"start":"a","finish":"b","initial_fuel_gallons":51}'):
            response = self.client.post("/api/routes/", payload, content_type="application/json")
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/routes/").status_code, 405)
        self.assertEqual(self.client.post("/api/routes/", "x", content_type="text/plain").status_code, 415)

    @patch("routeplanner.views.nearby_stations", return_value=[candidate(450, 3)])
    @patch("routeplanner.views.road_route", return_value=Route(((-100, 39), (-100, 40), (-101, 41)), 700, 36000))
    @patch("routeplanner.views.geocode", return_value=Place("Example", "KS", -100, 39, 10))
    @patch("routeplanner.views.stations", return_value=())
    def test_plan_returns_cost_geojson_and_renderable_svg(self, _stations, _geocode, routing, _nearby):
        response = self.client.post("/api/routes/", {"start": "Start & <Town>", "finish": "Finish"},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan["fuel"]["total_cost_usd"], 60)
        self.assertEqual(plan["fuel"]["stops"][0]["mile_from_start"], 450)
        self.assertEqual(plan["map"]["features"][0]["geometry"]["type"], "LineString")
        svg = self.client.get(plan["map_url"])
        self.assertEqual(svg.status_code, 200)
        self.assertEqual(ElementTree.fromstring(svg.content).tag, "{http://www.w3.org/2000/svg}svg")
        routing.assert_called_once()

    @patch("routeplanner.providers.get_json")
    def test_repeated_coordinates_reuse_cached_provider_route(self, get_json):
        get_json.return_value = {"code": "Ok", "routes": [
            {"geometry": {"coordinates": [[-100, 39], [-101, 40]]}, "distance": 160934.4, "duration": 7200}
        ]}
        start = Place("Start", "KS", -100, 39, 10)
        finish = Place("Finish", "KS", -101, 40, 10)
        self.assertAlmostEqual(road_route(start, finish).miles, 100)
        self.assertAlmostEqual(road_route(start, finish).miles, 100)
        get_json.assert_called_once()
