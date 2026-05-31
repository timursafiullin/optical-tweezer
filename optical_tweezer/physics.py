import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ForceComponents:
    intensity: float
    intensity_gradient: np.ndarray
    gradient: np.ndarray
    radiation_pressure: np.ndarray
    total: np.ndarray


def rayleigh_force_components(
    position,
    radius,
    n_medium,
    n_particle,
    d,
    gaussian_enabled,
    lens_enabled,
    lens_y,
    lens_half_width,
    focus_point,
    wavelength,
    gradient_gain,
    radiation_pressure_gain,
    eps=1.0e-10,
):
    """
    Normalized Rayleigh-style force model for the visualization.

    The force directions follow the physical formulas:
    F_grad is proportional to alpha * grad(I), while radiation pressure
    is proportional to I and points along beam propagation.
    """
    position = np.asarray(position, dtype=float)
    focus_point = np.asarray(focus_point, dtype=float)

    if lens_enabled:
        intensity, grad_i, propagation = focused_gaussian_intensity_gradient(
            position=position,
            d=d,
            lens_y=lens_y,
            lens_half_width=lens_half_width,
            focus_point=focus_point,
            wavelength=wavelength,
            eps=eps,
        )
    else:
        intensity, grad_i, propagation = collimated_intensity_gradient(
            position=position,
            d=d,
            gaussian_enabled=gaussian_enabled,
            eps=eps,
        )

    m = n_particle / max(n_medium, eps)
    m2 = m * m
    contrast = (m2 - 1.0) / (m2 + 2.0)

    radius3 = radius**3
    radius6 = radius**6

    gradient_force = gradient_gain * n_medium * radius3 * contrast * grad_i
    radiation_pressure_force = (
        radiation_pressure_gain
        * n_medium
        * radius6
        * contrast
        * contrast
        * intensity
        * propagation
    )
    total_force = gradient_force + radiation_pressure_force

    return ForceComponents(
        intensity=float(intensity),
        intensity_gradient=grad_i,
        gradient=gradient_force,
        radiation_pressure=radiation_pressure_force,
        total=total_force,
    )


def collimated_intensity_gradient(position, d, gaussian_enabled, eps=1.0e-10):
    position = np.asarray(position, dtype=float)
    propagation = np.array([0.0, -1.0], dtype=float)

    if not gaussian_enabled or abs(d) < eps:
        return 1.0, np.zeros(2, dtype=float), propagation

    x = float(position[0])
    width2 = d * d
    intensity = math.exp(-2.0 * x * x / width2)
    grad_x = intensity * (-4.0 * x / width2)
    return intensity, np.array([grad_x, 0.0], dtype=float), propagation


def focused_gaussian_intensity_gradient(
    position,
    d,
    lens_y,
    lens_half_width,
    focus_point,
    wavelength,
    eps=1.0e-10,
):
    position = np.asarray(position, dtype=float)
    focus_point = np.asarray(focus_point, dtype=float)

    aperture = max(min(abs(d), abs(lens_half_width)), eps)
    focal_distance = max(abs(float(lens_y) - float(focus_point[1])), eps)
    numerical_aperture = aperture / math.sqrt(aperture * aperture + focal_distance * focal_distance)
    waist = max(0.16 * max(abs(d), eps), wavelength / (math.pi * max(numerical_aperture, eps)))
    rayleigh_range = max(math.pi * waist * waist / max(wavelength, eps), eps)

    x = float(position[0] - focus_point[0])
    s = float(focus_point[1] - position[1])
    q = 1.0 + (s / rayleigh_range) ** 2
    waist2_q = waist * waist * q

    intensity = (1.0 / q) * math.exp(-2.0 * x * x / waist2_q)
    grad_x = intensity * (-4.0 * x / waist2_q)

    q_prime = 2.0 * s / (rayleigh_range * rayleigh_range)
    dlog_i_ds = q_prime * (-1.0 / q + 2.0 * x * x / (waist * waist * q * q))
    grad_y = -intensity * dlog_i_ds

    propagation = np.array([0.0, -1.0], dtype=float)
    return intensity, np.array([grad_x, grad_y], dtype=float), propagation
