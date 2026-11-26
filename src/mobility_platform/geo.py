import json

Ring = list[list[float]]


def point_in_ring(longitude: float, latitude: float, ring: Ring) -> bool:
    inside = False
    previous = ring[-1]
    for current in ring:
        x1, y1 = previous[0], previous[1]
        x2, y2 = current[0], current[1]
        if (y1 > latitude) != (y2 > latitude):
            crossing = (x2 - x1) * (latitude - y1) / (y2 - y1) + x1
            if longitude < crossing:
                inside = not inside
        previous = current
    return inside


def polygons_of(geometry_json: str) -> list[list[Ring]]:
    geometry = json.loads(geometry_json)
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    raise ValueError(f"Unsupported geometry type {geometry['type']}")


def contains(geometry_json: str, longitude: float, latitude: float) -> bool:
    for outer, *holes in polygons_of(geometry_json):
        if point_in_ring(longitude, latitude, outer) and not any(
            point_in_ring(longitude, latitude, hole) for hole in holes
        ):
            return True
    return False


def find_zone(shapes: list[tuple[int, str]], longitude: float, latitude: float) -> int | None:
    return next(
        (zone_id for zone_id, geometry in shapes if contains(geometry, longitude, latitude)),
        None,
    )
