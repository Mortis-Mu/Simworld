"""Disaster event models for emergency rescue scenarios."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Tuple

from simworld.utils.vector import Vector


class DisasterType(str, Enum):
    FIRE = 'fire'
    TRAFFIC_ACCIDENT = 'traffic_accident'
    BUILDING_COLLAPSE = 'building_collapse'
    FLOOD = 'flood'
    OTHER = 'other'


class DisasterSeverity(str, Enum):
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    CRITICAL = 'critical'


@dataclass(slots=True)
class DisasterEvent:
    disaster_type: DisasterType
    position: Vector
    severity: DisasterSeverity = DisasterSeverity.MEDIUM
    radius: float = 50.0
    spread_rate: float = 0.0
    blocked_roads: Tuple[str, ...] = ()
    meta: Dict[str, object] = field(default_factory=dict)
    is_active: bool = True

    def risk_score(self) -> float:
        base = {
            DisasterSeverity.LOW: 1.0,
            DisasterSeverity.MEDIUM: 2.0,
            DisasterSeverity.HIGH: 3.0,
            DisasterSeverity.CRITICAL: 4.0,
        }[self.severity]
        return round(base + max(self.radius, 0.0) / 100.0 + max(self.spread_rate, 0.0), 4)

    def affects(self, location: Vector) -> bool:
        return self.position.distance(location) <= self.radius

    def block_road(self, road_id: str) -> None:
        if road_id not in self.blocked_roads:
            self.blocked_roads = (*self.blocked_roads, road_id)

    def deactivate(self) -> None:
        self.is_active = False

    def to_dict(self) -> dict:
        return {
            'disaster_type': self.disaster_type.value,
            'position': {'x': self.position.x, 'y': self.position.y},
            'severity': self.severity.value,
            'radius': self.radius,
            'spread_rate': self.spread_rate,
            'blocked_roads': list(self.blocked_roads),
            'meta': self.meta,
            'is_active': self.is_active,
        }
