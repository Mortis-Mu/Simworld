"""Evaluation metrics for rescue simulations."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass(slots=True)
class RescueMetrics:
    response_time: float = 0.0
    travel_time: float = 0.0
    rescue_success_rate: float = 0.0
    route_length: float = 0.0
    resource_utilization: float = 0.0
    tasks_completed: int = 0
    tasks_total: int = 0
    average_eta: float = 0.0
    average_route_risk: float = 0.0
    extra: Dict[str, float] = field(default_factory=dict)


class RescueEvaluation:
    def __init__(self):
        self.metrics = RescueMetrics()

    def update(self, **kwargs) -> RescueMetrics:
        for key, value in kwargs.items():
            if hasattr(self.metrics, key):
                setattr(self.metrics, key, value)
            else:
                self.metrics.extra[key] = value
        return self.metrics

    def evaluate(self, tasks, routes) -> RescueMetrics:
        tasks = list(tasks)
        routes = list(routes)
        completed = sum(1 for task in tasks if getattr(task, 'status', None).value == 'completed')
        route_length = sum(getattr(route, 'estimated_distance', 0.0) for route in routes)
        average_eta = sum(getattr(route, 'estimated_eta', 0.0) for route in routes) / len(routes) if routes else 0.0
        average_risk = sum(getattr(route, 'risk_score', 0.0) for route in routes) / len(routes) if routes else 0.0
        success_rate = completed / len(tasks) if tasks else 0.0
        return self.update(
            tasks_completed=completed,
            tasks_total=len(tasks),
            rescue_success_rate=round(success_rate, 4),
            route_length=round(route_length, 4),
            average_eta=round(average_eta, 2),
            average_route_risk=round(average_risk, 4),
        )

    def summary(self) -> dict:
        return {
            'response_time': self.metrics.response_time,
            'travel_time': self.metrics.travel_time,
            'rescue_success_rate': self.metrics.rescue_success_rate,
            'route_length': self.metrics.route_length,
            'resource_utilization': self.metrics.resource_utilization,
            'tasks_completed': self.metrics.tasks_completed,
            'tasks_total': self.metrics.tasks_total,
            'average_eta': self.metrics.average_eta,
            'average_route_risk': self.metrics.average_route_risk,
            'extra': dict(self.metrics.extra),
        }
