import json

from mobility_platform.geo import contains, find_zone
from tests.sample_data import square


def test_point_inside_and_outside_polygon():
    geometry = square(0, 0, 10)
    assert contains(geometry, 5, 5)
    assert not contains(geometry, 15, 5)


def test_holes_are_excluded():
    outer = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
    hole = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
    geometry = json.dumps({"type": "Polygon", "coordinates": [outer, hole]})
    assert not contains(geometry, 5, 5)
    assert contains(geometry, 2, 2)


def test_find_zone_returns_none_outside_all_zones():
    assert find_zone([(1, square(0, 0, 1))], 5, 5) is None
