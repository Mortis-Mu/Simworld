"""Task dispatching logic for emergency rescue."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Dict, List, Optional

from simworld.emergency.disaster import DisasterEvent
from simworld.utils.vector import Vector


class TaskPriority(IntEnum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


class TaskStatus(str, Enum):
    PENDING = 'pending'
    ASSIGNED = 'assigned'
    IN_PROGRESS = 'in_progress'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


@dataclass(slots=True)
class RescueTask:
    task_id: str
    title: str
    target: Vector
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    assignee: Optional[str] = None
    payload: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            'task_id': self.task_id,
            'title': self.title,
            'target': {'x': self.target.x, 'y': self.target.y},
            'priority': self.priority.name.lower(),
            'priority_value': int(self.priority),
            'status': self.status.value,
            'assignee': self.assignee,
            'payload': self.payload,
        }


class RescueDispatcher:
    def __init__(self):
        self.tasks: List[RescueTask] = []

    def create_task(self, task: RescueTask) -> RescueTask:
        self.tasks.append(task)
        self.tasks.sort(key=lambda t: (-int(t.priority), t.task_id))
        return task

    def plan_from_disaster(self, disaster: DisasterEvent, task_id: str, title: str) -> RescueTask:
        priority = TaskPriority.URGENT if disaster.severity.name in {'HIGH', 'CRITICAL'} else TaskPriority.HIGH
        task = RescueTask(task_id=task_id, title=title, target=disaster.position, priority=priority)
        task.payload['disaster'] = disaster.to_dict()
        task.payload['required_resources'] = self._required_resources(disaster)
        return self.create_task(task)

    def plan_from_report(self, report, task_prefix: str = 'task') -> List[RescueTask]:
        disaster = report.disaster
        tasks = []
        if report.firefighting_required:
            tasks.append(self._make_task(f'{task_prefix}_fire', 'Fire suppression', disaster, 'fire_truck'))
        if report.medical_required:
            tasks.append(self._make_task(f'{task_prefix}_medical', 'Casualty rescue and transport', disaster, 'ambulance'))
        if report.evacuation_required:
            tasks.append(self._make_task(f'{task_prefix}_evacuation', 'Evacuate nearby civilians', disaster, 'rescue_team'))
        if not tasks:
            tasks.append(self._make_task(f'{task_prefix}_inspection', 'Inspect incident area', disaster, 'inspection_team'))
        for task in tasks:
            task.payload['situation_report'] = report.to_dict()
            self.create_task(task)
        return tasks

    def assign_task(self, task_id: str, assignee: str) -> RescueTask:
        task = self.get_task(task_id)
        task.assignee = assignee
        task.status = TaskStatus.ASSIGNED
        return task

    def auto_assign(self, resources: Dict[str, Vector]) -> List[RescueTask]:
        assignments = []
        available = dict(resources)
        for task in self.pending_tasks():
            resource_type = str(task.payload.get('resource_type', ''))
            candidates = {
                name: position for name, position in available.items()
                if not resource_type or resource_type in name
            }
            if not candidates:
                candidates = available
            if not candidates:
                break
            assignee = min(candidates, key=lambda name: candidates[name].distance(task.target))
            self.assign_task(task.task_id, assignee)
            assignments.append(task)
            available.pop(assignee, None)
        return assignments

    def update_status(self, task_id: str, status: TaskStatus) -> RescueTask:
        task = self.get_task(task_id)
        task.status = status
        return task

    def get_task(self, task_id: str) -> RescueTask:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        raise KeyError(f'Task not found: {task_id}')

    def pending_tasks(self) -> List[RescueTask]:
        return [task for task in self.tasks if task.status == TaskStatus.PENDING]

    def to_dict(self) -> dict:
        return {'tasks': [task.to_dict() for task in self.tasks]}

    def _make_task(self, task_id: str, title: str, disaster: DisasterEvent, resource_type: str) -> RescueTask:
        priority = TaskPriority.URGENT if disaster.severity.name in {'HIGH', 'CRITICAL'} else TaskPriority.HIGH
        task = RescueTask(task_id=task_id, title=title, target=disaster.position, priority=priority)
        task.payload['disaster'] = disaster.to_dict()
        task.payload['resource_type'] = resource_type
        return task

    def _required_resources(self, disaster: DisasterEvent) -> List[str]:
        resources = []
        if disaster.disaster_type.value == 'fire':
            resources.append('fire_truck')
        if disaster.severity.name in {'HIGH', 'CRITICAL'}:
            resources.append('ambulance')
        resources.append('rescue_team')
        return resources
