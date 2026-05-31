from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class SimulationConfig:
    base_radius: float = 1.0
    n_medium_default: float = 1.33
    initial_radius: float = 1.0
    initial_d: float = 1.8
    initial_x_shift: float = 0.0
    initial_n_particle: float = 1.55
    initial_lens_distance: float = 2.2
    initial_lens_half_width: float = 2.3
    x_limit: float = 4.7
    y_limit: float = 3.25
    y_start: float = 2.85
    eps: float = 1.0e-10
    surface_eps: float = 1.0e-6
    max_internal_reflections: int = 8
    physical_wavelength: float = 0.65
    gradient_force_gain: float = 1.4
    radiation_pressure_force_gain: float = 8.0
    force_arrow_reference: float = 0.35
    ray_count: int = 7
    ray_span_fraction: float = 0.84
    initial_direction: np.ndarray = field(
        default_factory=lambda: np.array([0.0, -1.0], dtype=float)
    )

    @property
    def initial_focal_distance(self):
        return self.initial_lens_distance


CONFIG = SimulationConfig()
