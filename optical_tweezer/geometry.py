import math

import numpy as np


def normalize(v, eps=1.0e-10):
    """Return a unit vector. A zero vector is returned unchanged."""
    v = np.asarray(v, dtype=float)
    norm = np.linalg.norm(v)
    if norm < eps:
        return v.copy()
    return v / norm


def ray_circle_intersection(origin, direction, center, radius, eps=1.0e-10):
    """
    Find the nearest positive intersection parameter t for
    r(t) = origin + t * direction, t >= 0, with a circle.
    """
    origin = np.asarray(origin, dtype=float)
    direction = normalize(direction, eps)
    center = np.asarray(center, dtype=float)

    oc = origin - center
    coef_t2 = float(np.dot(direction, direction))
    coef_t1 = 2.0 * float(np.dot(oc, direction))
    coef_t0 = float(np.dot(oc, oc) - radius * radius)

    discriminant = coef_t1 * coef_t1 - 4.0 * coef_t2 * coef_t0
    if discriminant < -eps:
        return None

    if abs(discriminant) < eps:
        discriminant = 0.0

    sqrt_discriminant = math.sqrt(discriminant)
    denom = 2.0 * coef_t2
    roots = (
        (-coef_t1 - sqrt_discriminant) / denom,
        (-coef_t1 + sqrt_discriminant) / denom,
    )
    positive_roots = [t for t in roots if t > eps]
    if not positive_roots:
        return None

    return min(positive_roots)


def refract(I, N, n1, n2, eps=1.0e-10):
    """
    Refract a ray by Snell's law in vector form.

    Returns None for total internal reflection.
    """
    I = normalize(I, eps)
    N = normalize(N, eps)

    cosi = -float(np.dot(N, I))
    if cosi < 0.0:
        N = -N
        cosi = -cosi

    eta = n1 / n2
    k = 1.0 - eta * eta * (1.0 - cosi * cosi)
    if k < -eps:
        return None

    k = max(k, 0.0)
    T = eta * I + (eta * cosi - math.sqrt(k)) * N
    return normalize(T, eps)


def reflect(I, N, eps=1.0e-10):
    """Reflect incident direction I from a surface with normal N."""
    I = normalize(I, eps)
    N = normalize(N, eps)
    return normalize(I - 2.0 * float(np.dot(I, N)) * N, eps)


def ray_endpoint_in_box(
    origin,
    direction,
    x_limit,
    y_limit,
    eps=1.0e-10,
    surface_eps=1.0e-6,
):
    """Extend a ray until it reaches the visible plotting rectangle."""
    origin = np.asarray(origin, dtype=float)
    direction = normalize(direction, eps)
    x, y = origin
    dx, dy = direction

    candidates = []
    if dx > eps:
        candidates.append((x_limit - x) / dx)
    elif dx < -eps:
        candidates.append((-x_limit - x) / dx)

    if dy > eps:
        candidates.append((y_limit - y) / dy)
    elif dy < -eps:
        candidates.append((-y_limit - y) / dy)

    positive = [t for t in candidates if t > surface_eps]
    if not positive:
        return origin + direction * (2.0 * y_limit)

    return origin + min(positive) * direction
