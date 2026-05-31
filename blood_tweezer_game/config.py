from dataclasses import dataclass


@dataclass(frozen=True)
class GameConfig:
    window_width: int = 1280
    window_height: int = 820
    sidebar_width: int = 310

    world_width_um: float = 150.0
    world_height_um: float = 96.0

    medium_n_default: float = 1.335
    medium_n_min: float = 1.300
    medium_n_max: float = 1.430

    beam_diameter_default_um: float = 11.0
    beam_diameter_min_um: float = 2.4
    beam_diameter_max_um: float = 22.0

    laser_power_default_mw: float = 90.0
    laser_power_min_mw: float = 5.0
    laser_power_max_mw: float = 220.0

    viscosity_default: float = 1.25
    viscosity_min: float = 0.55
    viscosity_max: float = 4.0

    gradient_force_gain: float = 620.0
    scattering_force_gain: float = 1.35
    drag_gain: float = 7.6
    brownian_force_gain: float = 18.0
    background_flow_um_s: float = 1.1
    max_speed_um_s: float = 85.0

    capture_hold_seconds: float = 0.85
    capture_speed_limit_um_s: float = 12.0
    capture_core_fraction: float = 0.28

    target_score: int = 600
    non_target_score: int = 120

    update_ms: int = 16
    max_dt_seconds: float = 0.035
    random_seed: int = 20260531


CONFIG = GameConfig()
