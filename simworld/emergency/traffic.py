"""Emergency traffic control helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, Set


@dataclass(slots=True)
class EmergencyTrafficController:
    closed_roads: Set[str] = field(default_factory=set)
    green_lanes: Set[str] = field(default_factory=set)
    signal_plan: Dict[str, str] = field(default_factory=dict)

    def close_road(self, road_id: str) -> None:
        self.closed_roads.add(road_id)
        self.signal_plan[road_id] = 'closed'

    def open_road(self, road_id: str) -> None:
        self.closed_roads.discard(road_id)
        self.signal_plan[road_id] = 'open'

    def prioritize_road(self, road_id: str) -> None:
        if road_id not in self.closed_roads:
            self.green_lanes.add(road_id)
            self.signal_plan[road_id] = 'priority_green_wave'

    def apply_disaster(self, disaster) -> None:
        for road_id in disaster.blocked_roads:
            self.close_road(road_id)
        for road_id in disaster.meta.get('affected_roads', []):
            self.close_road(road_id)

    def apply_report(self, report) -> None:
        for road_id in report.affected_roads:
            self.close_road(road_id)

    def apply_route_priority(self, route, prefix: str = 'route_segment') -> None:
        steps = getattr(route, 'steps', [])
        for index in range(max(len(steps) - 1, 0)):
            self.prioritize_road(f'{prefix}_{index}')

    def apply_manual_priority(self, road_ids: Iterable[str]) -> None:
        for road_id in road_ids:
            self.prioritize_road(road_id)

    def push_to_ue(self, communicator, traffic_signal_ids: Iterable[int] = ()) -> Dict[int, str]:
        applied = {}
        for signal_id in traffic_signal_ids:
            communicator.traffic_signal_switch_to(signal_id, 'green')
            applied[int(signal_id)] = 'green'
        return applied

    def reset(self) -> None:
        self.closed_roads.clear()
        self.green_lanes.clear()
        self.signal_plan.clear()

    def to_dict(self) -> dict:
        return {
            'closed_roads': sorted(self.closed_roads),
            'green_lanes': sorted(self.green_lanes),
            'signal_plan': dict(sorted(self.signal_plan.items())),
        }
