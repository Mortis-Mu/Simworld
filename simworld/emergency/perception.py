"""Situation awareness models and perception agent for emergency rescue."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from simworld.emergency.disaster import DisasterEvent
from simworld.map.map import Map
from simworld.utils.vector import Vector


@dataclass(slots=True)
class SituationReport:
    event_id: str
    disaster: DisasterEvent
    risk_score: float
    affected_roads: List[str] = field(default_factory=list)
    affected_agents: List[str] = field(default_factory=list)
    casualties_estimate: int = 0
    evacuation_required: bool = False
    medical_required: bool = False
    firefighting_required: bool = False
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            'event_id': self.event_id,
            'disaster': self.disaster.to_dict(),
            'risk_score': self.risk_score,
            'affected_roads': list(self.affected_roads),
            'affected_agents': list(self.affected_agents),
            'casualties_estimate': self.casualties_estimate,
            'evacuation_required': self.evacuation_required,
            'medical_required': self.medical_required,
            'firefighting_required': self.firefighting_required,
            'recommendations': list(self.recommendations),
        }


class DisasterPerceptionAgent:
    def __init__(self, map_obj: Optional[Map] = None):
        self.map = map_obj

    def analyze(
        self,
        disaster: DisasterEvent,
        event_id: str = 'event_001',
        observed_agents: Optional[Dict[str, Vector]] = None,
    ) -> SituationReport:
        affected_roads = self._infer_affected_roads(disaster)
        affected_agents = self._infer_affected_agents(disaster, observed_agents or {})
        casualties_estimate = self._estimate_casualties(disaster, affected_agents)
        disaster.meta.setdefault('affected_roads', affected_roads)
        disaster.meta.setdefault('casualties_estimate', casualties_estimate)

        report = SituationReport(
            event_id=event_id,
            disaster=disaster,
            risk_score=disaster.risk_score(),
            affected_roads=affected_roads,
            affected_agents=affected_agents,
            casualties_estimate=casualties_estimate,
            evacuation_required=disaster.risk_score() >= 20 or casualties_estimate > 0,
            medical_required=casualties_estimate > 0 or disaster.severity.value in {'high', 'critical'},
            firefighting_required=disaster.disaster_type.value == 'fire',
        )
        report.recommendations = self._recommend(report)
        return report

    def _infer_affected_roads(self, disaster: DisasterEvent) -> List[str]:
        affected = list(disaster.blocked_roads)
        if self.map is None:
            return affected

        for index, road in enumerate(getattr(self.map, 'roads', [])):
            if disaster.affects(road.center) or disaster.affects(road.start) or disaster.affects(road.end):
                road_id = f'road_{index}'
                if road_id not in affected:
                    affected.append(road_id)
        return affected

    def _infer_affected_agents(self, disaster: DisasterEvent, observed_agents: Dict[str, Vector]) -> List[str]:
        return [agent_id for agent_id, position in observed_agents.items() if disaster.affects(position)]

    def _estimate_casualties(self, disaster: DisasterEvent, affected_agents: Iterable[str]) -> int:
        explicit = disaster.meta.get('casualties')
        if isinstance(explicit, int):
            return explicit
        severity_factor = {
            'low': 0,
            'medium': 1,
            'high': 2,
            'critical': 4,
        }[disaster.severity.value]
        return max(len(list(affected_agents)), severity_factor)

    def _recommend(self, report: SituationReport) -> List[str]:
        actions = []
        if report.firefighting_required:
            actions.append('dispatch_fire_truck')
        if report.medical_required:
            actions.append('dispatch_ambulance')
        if report.evacuation_required:
            actions.append('evacuate_civilians')
        if report.affected_roads:
            actions.append('close_affected_roads')
        actions.append('prioritize_rescue_route')
        return actions
