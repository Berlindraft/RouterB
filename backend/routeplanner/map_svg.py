import math
from xml.etree.ElementTree import Element, SubElement, tostring


def render_map(coordinates, stops, start, finish, miles, cost):
    min_lon, max_lon = min(p[0] for p in coordinates), max(p[0] for p in coordinates)
    min_lat, max_lat = min(p[1] for p in coordinates), max(p[1] for p in coordinates)
    center_lon, center_lat = (min_lon + max_lon) / 2, (min_lat + max_lat) / 2
    longitude_scale = max(0.06, math.cos(math.radians(center_lat)))
    scale = min(840 / max((max_lon - min_lon) * longitude_scale, 0.05),
                350 / max(max_lat - min_lat, 0.05))

    def project(point):
        lon, lat = point
        return 480 + (lon - center_lon) * longitude_scale * scale, 290 - (lat - center_lat) * scale

    tree = Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "viewBox": "0 0 960 540",
                           "role": "img", "aria-labelledby": "title"})
    title = f"{start[:65]} to {finish[:65]}"
    SubElement(tree, "title", id="title").text = title
    SubElement(tree, "rect", width="960", height="540", rx="18", fill="#101827")
    SubElement(tree, "rect", x="22", y="93", width="916", height="390", rx="12", fill="#172337")
    labels = SubElement(tree, "g", {"font-family": "system-ui,sans-serif", "fill": "#f8fafc"})
    SubElement(labels, "text", {"x": "32", "y": "44", "font-size": "22"}).text = title
    SubElement(labels, "text", x="32", y="72").text = (
        f"{miles:,.1f} mi · {len(stops)} fuel stops · USD {cost:,.2f} en route"
    )
    SubElement(labels, "text", {"x": "32", "y": "514", "font-size": "13"}).text = (
        "Green start · Pink finish · Numbered fuel stops · © OpenStreetMap contributors"
    )
    SubElement(tree, "polyline", {
        "points": " ".join(f"{x:.2f},{y:.2f}" for x, y in map(project, coordinates)),
        "fill": "none", "stroke": "#60a5fa", "stroke-width": "4", "stroke-linejoin": "round",
    })
    for point, name, color in [(coordinates[0], start, "#22c55e"), (coordinates[-1], finish, "#f472b6")]:
        x, y = project(point)
        marker = SubElement(tree, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r="7", fill=color, stroke="#fff")
        SubElement(marker, "title").text = name
    for number, stop in enumerate(stops, start=1):
        x, y = project(stop["route_position"])
        marker = SubElement(tree, "g", {"font-family": "system-ui,sans-serif"})
        SubElement(marker, "title").text = f'{stop["name"]} · mile {stop["mile_from_start"]:,.2f}'
        SubElement(marker, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r="12", fill="#fbbf24")
        SubElement(marker, "text", {"x": f"{x:.2f}", "y": f"{y + 4:.2f}", "text-anchor": "middle",
                                    "fill": "#111827", "font-size": "12"}).text = str(number)
    return tostring(tree, encoding="utf-8")
