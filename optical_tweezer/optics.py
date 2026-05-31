import math
from dataclasses import dataclass

import numpy as np

from .geometry import (
    normalize,
    ray_circle_intersection,
    ray_endpoint_in_box,
    reflect,
    refract,
)


@dataclass(frozen=True)
class Segment:
    start: np.ndarray
    end: np.ndarray
    kind: str


@dataclass(frozen=True)
class TraceResult:
    segments: list
    final_direction: np.ndarray
    tir_points: list


def segment(start, end, kind):
    return Segment(
        start=np.asarray(start, dtype=float),
        end=np.asarray(end, dtype=float),
        kind=kind,
    )


def gaussian_visual_weight(x, d, enabled, eps=1.0e-10):
    if not enabled or abs(d) < eps:
        return 1.0
    return float(math.exp(-2.0 * x * x / (d * d)))


def trace_ray(
    origin,
    direction,
    center,
    radius,
    n_medium,
    n_particle,
    x_limit,
    y_limit,
    eps=1.0e-10,
    surface_eps=1.0e-6,
    max_internal_reflections=8,
):
    """Trace one ray through a circular particle."""
    origin = np.asarray(origin, dtype=float)
    direction = normalize(direction, eps)
    center = np.asarray(center, dtype=float)

    segments = []
    tir_points = []

    t_entry = ray_circle_intersection(origin, direction, center, radius, eps)
    if t_entry is None:
        end = ray_endpoint_in_box(origin, direction, x_limit, y_limit, eps, surface_eps)
        return TraceResult([segment(origin, end, "straight")], direction, tir_points)

    entry_point = origin + t_entry * direction
    segments.append(segment(origin, entry_point, "incident"))

    entry_normal = normalize(entry_point - center, eps)
    inside_direction = refract(direction, entry_normal, n_medium, n_particle, eps)
    if inside_direction is None:
        reflected_direction = reflect(direction, entry_normal, eps)
        reflected_start = entry_point + reflected_direction * surface_eps
        reflected_end = ray_endpoint_in_box(
            reflected_start, reflected_direction, x_limit, y_limit, eps, surface_eps
        )
        segments.append(segment(entry_point, reflected_end, "tir_reflection"))
        tir_points.append(entry_point)
        return TraceResult(segments, reflected_direction, tir_points)

    current_point = entry_point
    current_direction = inside_direction

    for _ in range(max_internal_reflections):
        inside_start = current_point + current_direction * surface_eps
        t_exit = ray_circle_intersection(
            inside_start, current_direction, center, radius, eps
        )

        if t_exit is None:
            fallback_end = ray_endpoint_in_box(
                current_point, current_direction, x_limit, y_limit, eps, surface_eps
            )
            segments.append(segment(current_point, fallback_end, "internal_fallback"))
            return TraceResult(segments, current_direction, tir_points)

        exit_point = inside_start + t_exit * current_direction
        segments.append(segment(current_point, exit_point, "inside"))

        exit_normal = normalize(exit_point - center, eps)
        outgoing_direction = refract(
            current_direction, exit_normal, n_particle, n_medium, eps
        )

        if outgoing_direction is not None:
            outgoing_start = exit_point + outgoing_direction * surface_eps
            outgoing_end = ray_endpoint_in_box(
                outgoing_start, outgoing_direction, x_limit, y_limit, eps, surface_eps
            )
            segments.append(segment(exit_point, outgoing_end, "outgoing"))
            return TraceResult(segments, outgoing_direction, tir_points)

        tir_points.append(exit_point)
        current_point = exit_point
        current_direction = reflect(current_direction, exit_normal, eps)

    return TraceResult(segments, current_direction, tir_points)
