"""Emergency route planning helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Optional

from simworld.map.map import Map, Node
from simworld.utils.vector import Vector


@dataclass(slots=True)
class RouteStep:
    position: Vector
    note: str = ''

    def to_dict(self) -> dict:
        return {
            'position': {'x': self.position.x, 'y': self.position.y},
            'note': self.note,
        }


@dataclass(slots=True)
class PlannedRoute:
    start: Vector
    end: Vector
    steps: List[RouteStep] = field(default_factory=list)
    path_nodes: List[object] = field(default_factory=list)
    estimated_distance: float = 0.0
    estimated_eta: float = 0.0
    risk_score: float = 0.0
    blocked_roads: List[str] = field(default_factory=list)
    status: str = 'planned'

    def waypoints(self) -> List[Vector]:
        return [step.position for step in self.steps]

    def to_dict(self) -> dict:
        return {
            'start': {'x': self.start.x, 'y': self.start.y},
            'end': {'x': self.end.x, 'y': self.end.y},
            'steps': [step.to_dict() for step in self.steps],
            'estimated_distance': self.estimated_distance,
            'estimated_eta': self.estimated_eta,
            'risk_score': self.risk_score,
            'blocked_roads': list(self.blocked_roads),
            'status': self.status,
        }


class EmergencyPlanner:
    def __init__(self, map_obj: Optional[Map] = None, default_speed: float = 1000.0):
        self.map = map_obj
        self.default_speed = default_speed

    def plan(
        self,
        start: Vector,
        end: Vector,
        blocked_roads: Optional[Iterable[str]] = None,
        disaster_position: Optional[Vector] = None,
        disaster_radius: float = 0.0,
    ) -> PlannedRoute:
        route = PlannedRoute(start=start, end=end, blocked_roads=list(blocked_roads or []))
        if self.map is None or not getattr(self.map, 'nodes', None):
            route.steps = [RouteStep(start, 'start'), RouteStep(end, 'end')]
            self._finalize(route, disaster_position, disaster_radius)
            return route

        start_node = self.map.get_closest_node(start)
        end_node = self.map.get_closest_node(end)
        try:
            path = self.map.get_shortest_path(start_node, end_node)
        except Exception:
            path = None

        if path:
            route.path_nodes = list(path)
            route.steps = [RouteStep(start, 'start')]
            route.steps.extend(RouteStep(node.position, getattr(node, 'type', 'path_node')) for node in path)
            route.steps.append(RouteStep(end, 'target'))
            route.status = 'road_network_path'
        else:
            route.steps = [RouteStep(start, 'start'), RouteStep(end, 'target')]
            route.status = 'direct_fallback'

        self._finalize(route, disaster_position, disaster_radius)
        return route

    def _finalize(
        self,
        route: PlannedRoute,
        disaster_position: Optional[Vector] = None,
        disaster_radius: float = 0.0,
    ) -> None:
        route.estimated_distance = round(self._path_distance(route.waypoints()), 4)
        if self.default_speed > 0:
            route.estimated_eta = round(route.estimated_distance / self.default_speed, 2)
        route.risk_score = self._route_risk(route.waypoints(), disaster_position, disaster_radius, route.blocked_roads)

    def _path_distance(self, points: List[Vector]) -> float:
        if len(points) < 2:
            return 0.0
        return sum(points[i].distance(points[i + 1]) for i in range(len(points) - 1))

    def _route_risk(
        self,
        points: List[Vector],
        disaster_position: Optional[Vector],
        disaster_radius: float,
        blocked_roads: List[str],
    ) -> float:
        risk = len(blocked_roads) * 2.0
        if disaster_position is not None and disaster_radius > 0:
            for point in points:
                distance = point.distance(disaster_position)
                if distance <= disaster_radius:
                    risk += 5.0
                elif distance <= disaster_radius * 1.5:
                    risk += 2.0
        return round(risk, 4)


def route_points_to_nodes(points: Iterable[Vector]) -> List[Node]:
    return [Node(point, Vector(1, 0), 'route') for point in points]
