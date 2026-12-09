from bisect import bisect_right
from dataclasses import dataclass

from .providers import PlanningError

MPG = 10
TANK_GALLONS = 50
MAX_RANGE = MPG * TANK_GALLONS
EPS = 1e-7


@dataclass(frozen=True, slots=True)
class Purchase:
    candidate: tuple
    gallons: float
    cost: float


def optimize(distance, candidates, initial_gallons):
    """Minimize spend on a fixed linear route with a known initial fuel level."""
    if distance <= initial_gallons * MPG + EPS:
        return [], initial_gallons - distance / MPG
    candidates = sorted(candidates, key=lambda c: (c[0], c[3].price, c[1], c[3].site_id))
    miles = [candidate[0] for candidate in candidates]
    cheaper = [len(candidates)] * len(candidates)
    stack = []
    for index in range(len(candidates) - 1, -1, -1):
        price = candidates[index][3].price
        while stack and candidates[stack[-1]][3].price >= price:
            stack.pop()
        if stack:
            cheaper[index] = stack[-1]
        stack.append(index)

    def cheapest_reachable(at, reach, first):
        limit = bisect_right(miles, at + reach + EPS, lo=first)
        if first == limit:
            raise PlanningError("fuel_gap", "No priced fuel station in range on this route. Try starting with more fuel or a different trip.", 422)
        return min(range(first, limit), key=lambda i: (candidates[i][3].price, -miles[i], candidates[i][1]))

    fuel = initial_gallons
    mile = 0.0
    purchases = []
    index = cheapest_reachable(mile, fuel * MPG, 0)
    while True:
        candidate = candidates[index]
        fuel = max(0.0, fuel - (candidate[0] - mile) / MPG)
        mile = candidate[0]
        remaining = distance - mile
        if fuel * MPG + EPS >= remaining:
            return purchases, max(0.0, fuel - remaining / MPG)

        cheaper_index = cheaper[index]
        if cheaper_index < len(miles) and miles[cheaper_index] - mile <= MAX_RANGE + EPS:
            next_index = cheaper_index
            needed = (miles[next_index] - mile) / MPG
        else:
            needed = min(TANK_GALLONS, remaining / MPG)
            next_index = None if remaining <= MAX_RANGE + EPS else cheapest_reachable(mile, MAX_RANGE, index + 1)

        gallons = max(0.0, needed - fuel)
        if gallons > EPS:
            purchases.append(Purchase(candidate, gallons, gallons * candidate[3].price))
            fuel += gallons
        if next_index is None:
            return purchases, max(0.0, fuel - remaining / MPG)
        index = next_index
