from config import ZONES


def zone_of(p):
    x, y = float(p[0]), float(p[1])
    for name, z in ZONES.items():
        x1, y1, x2, y2 = z["rect"]
        if x1 <= x <= x2 and y1 <= y <= y2:
            return name
    return "Open floor"


def zone_type(name):
    return ZONES.get(name, {}).get("type", "general")


def dist_outside(p, name):
    """Metres from point to the zone rectangle (0 if inside)."""
    x1, y1, x2, y2 = ZONES[name]["rect"]
    dx = max(x1 - p[0], 0, p[0] - x2)
    dy = max(y1 - p[1], 0, p[1] - y2)
    return (dx * dx + dy * dy) ** 0.5


def depth_inside(p, name):
    """Metres inside the zone rectangle (negative if outside)."""
    x1, y1, x2, y2 = ZONES[name]["rect"]
    return min(p[0] - x1, x2 - p[0], p[1] - y1, y2 - p[1])
