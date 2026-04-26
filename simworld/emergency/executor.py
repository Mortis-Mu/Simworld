"""UE visualization and execution helpers for emergency rescue demos."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from simworld.agent.humanoid import Humanoid
from simworld.communicator.communicator import Communicator
from simworld.config import Config
from simworld.map.map import Map
from simworld.utils.vector import Vector


@dataclass(slots=True)
class RescueResource:
    resource_id: str
    resource_type: str
    position: Vector
    direction: Vector = field(default_factory=lambda: Vector(1, 0))
    ue_name: Optional[str] = None
    status: str = 'idle'

    def to_dict(self) -> dict:
        return {
            'resource_id': self.resource_id,
            'resource_type': self.resource_type,
            'position': {'x': self.position.x, 'y': self.position.y},
            'direction': {'x': self.direction.x, 'y': self.direction.y},
            'ue_name': self.ue_name,
            'status': self.status,
        }


class EmergencyUEExecutor:
    DEFAULT_ASSETS = {
        'fire_truck': '/Game/TrafficSystem/Vehicles/BP_Vehicle.BP_Vehicle_C',
        'ambulance': '/Game/TrafficSystem/Vehicles/BP_Vehicle.BP_Vehicle_C',
        'road_blocker': '/Game/CityDatabase/blueprints/BP_RoadBlocker.BP_RoadBlocker_C',
        'road_cone': '/Game/CityDatabase/blueprints/BP_RoadCone.BP_RoadCone_C',
        'waypoint': '/Game/CityDatabase/blueprints/BP_RoadCone.BP_RoadCone_C',
        'incident_marker': '/Game/CityDatabase/blueprints/BP_RoadCone.BP_RoadCone_C',
        'humanoid': '/Game/Human_Avatar/DefaultCharacter/Blueprint/BP_Default_Character.BP_Default_Character_C',
    }

    def __init__(
        self,
        communicator: Communicator,
        city_map: Optional[Map] = None,
        config: Optional[Config] = None,
        asset_overrides: Optional[Dict[str, str]] = None,
    ):
        self.communicator = communicator
        self.map = city_map
        self.config = config
        self.assets = dict(self.DEFAULT_ASSETS)
        if asset_overrides:
            self.assets.update(asset_overrides)
        self.resources: Dict[str, RescueResource] = {}
        self.humanoids: Dict[str, Humanoid] = {}
        self.spawned_objects: List[str] = []

    def register_resource(
        self,
        resource_id: str,
        resource_type: str,
        position: Vector,
        direction: Optional[Vector] = None,
    ) -> RescueResource:
        resource = RescueResource(
            resource_id=resource_id,
            resource_type=resource_type,
            position=position,
            direction=direction or Vector(1, 0),
        )
        self.resources[resource_id] = resource
        return resource

    def spawn_resource(self, resource_id: str) -> RescueResource:
        resource = self.resources[resource_id]
        if resource.resource_type in {'firefighter', 'rescue_team'}:
            humanoid = Humanoid(resource.position, resource.direction, map=self.map, communicator=self.communicator, config=self.config)
            self.communicator.spawn_agent(
                humanoid,
                name=resource.resource_id,
                model_path=self.assets['humanoid'],
                type='humanoid',
            )
            resource.ue_name = self.communicator.get_humanoid_name(humanoid.id)
            self.humanoids[resource_id] = humanoid
        else:
            resource.ue_name = f'GEN_EMG_{resource.resource_id}'
            self.communicator.spawn_object(
                resource.ue_name,
                self.assets.get(resource.resource_type, self.assets['fire_truck']),
                (resource.position.x, resource.position.y, 0),
                (0, self._yaw(resource.direction), 0),
            )
        resource.status = 'spawned'
        return resource

    def spawn_resources(self) -> Dict[str, RescueResource]:
        for resource_id in list(self.resources):
            self.spawn_resource(resource_id)
        return self.resources

    def spawn_incident_marker(self, disaster, name: str = 'GEN_EMG_incident_marker') -> str:
        self.communicator.spawn_object(
            name,
            self.assets['incident_marker'],
            (disaster.position.x, disaster.position.y, 120),
            (0, 0, 0),
        )
        self.communicator.unrealcv.set_scale((3, 3, 5), name)
        self.communicator.unrealcv.set_color(name, [255, 0, 0])
        self.spawned_objects.append(name)
        return name

    def spawn_blockade_markers(self, report, max_markers: int = 8) -> List[str]:
        names = []
        center = report.disaster.position
        for index, road_id in enumerate(report.affected_roads[:max_markers]):
            angle = 2 * math.pi * index / max(max_markers, 1)
            position = Vector(center.x + math.cos(angle) * report.disaster.radius, center.y + math.sin(angle) * report.disaster.radius)
            name = f'GEN_EMG_blockade_{road_id}'
            self.communicator.spawn_object(
                name,
                self.assets['road_blocker'],
                (position.x, position.y, 0),
                (0, math.degrees(angle), 0),
            )
            self.spawned_objects.append(name)
            names.append(name)
        return names

    def spawn_route_markers(self, route, prefix: str = 'GEN_EMG_route') -> List[str]:
        names = []
        for index, step in enumerate(route.steps):
            name = f'{prefix}_{index}'
            self.communicator.spawn_object(
                name,
                self.assets['waypoint'],
                (step.position.x, step.position.y, 30),
                (0, 0, 0),
            )
            self.communicator.unrealcv.set_scale((0.6, 0.6, 0.6), name)
            self.communicator.unrealcv.set_color(name, [0, 255, 0])
            self.spawned_objects.append(name)
            names.append(name)
        return names

    def execute_task(self, task, route, step_delay: float = 0.1, animate: bool = True) -> Dict[str, object]:
        if not task.assignee or task.assignee not in self.resources:
            return {'task_id': task.task_id, 'status': 'skipped', 'reason': 'task has no registered assignee'}

        resource = self.resources[task.assignee]
        if resource.ue_name is None:
            self.spawn_resource(resource.resource_id)

        resource.status = 'moving'
        points = [step.position for step in route.steps]
        if animate:
            self._move_object_along(resource, points, step_delay)
        if points:
            resource.position = points[-1]
        resource.status = 'arrived'
        return {'task_id': task.task_id, 'assignee': task.assignee, 'status': resource.status, 'waypoints': len(points)}

    def execute_tasks(self, tasks, routes: Dict[str, object], step_delay: float = 0.1, animate: bool = True) -> List[Dict[str, object]]:
        results = []
        for task in tasks:
            route = routes.get(task.task_id)
            if route is not None:
                results.append(self.execute_task(task, route, step_delay=step_delay, animate=animate))
        return results

    def resource_positions(self) -> Dict[str, Vector]:
        return {resource_id: resource.position for resource_id, resource in self.resources.items()}

    def summary(self) -> dict:
        return {resource_id: resource.to_dict() for resource_id, resource in self.resources.items()}

    def _move_object_along(self, resource: RescueResource, points: Iterable[Vector], step_delay: float) -> None:
        if not resource.ue_name:
            return
        points = list(points)
        for index, point in enumerate(points):
            next_point = points[index + 1] if index + 1 < len(points) else point
            yaw = self._yaw(next_point - point) if next_point != point else self._yaw(resource.direction)
            z = 600 if resource.resource_type in {'firefighter', 'rescue_team'} else 0
            self.communicator.unrealcv.set_location((point.x, point.y, z), resource.ue_name)
            self.communicator.unrealcv.set_orientation((0, yaw, 0), resource.ue_name)
            if step_delay > 0:
                time.sleep(step_delay)

    def _yaw(self, direction: Vector) -> float:
        normalized = direction.normalize()
        return math.degrees(math.atan2(normalized.y, normalized.x))
