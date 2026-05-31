from optical_tweezer.app import OpticalTweezerApp, main
from optical_tweezer.config import CONFIG
from optical_tweezer.geometry import normalize, ray_circle_intersection, reflect, refract
from optical_tweezer.optics import (
    gaussian_visual_weight,
    segment,
    trace_ray as _trace_ray,
)


BASE_RADIUS = CONFIG.base_radius
N_MEDIUM = CONFIG.n_medium_default
INITIAL_RADIUS = CONFIG.initial_radius
INITIAL_D = CONFIG.initial_d
INITIAL_X_SHIFT = CONFIG.initial_x_shift
INITIAL_N_PARTICLE = CONFIG.initial_n_particle
INITIAL_N_MEDIUM = CONFIG.n_medium_default
INITIAL_LENS_DISTANCE = CONFIG.initial_lens_distance
INITIAL_LENS_HALF_WIDTH = CONFIG.initial_lens_half_width
INITIAL_FOCAL_DISTANCE = CONFIG.initial_focal_distance
X_LIMIT = CONFIG.x_limit
Y_LIMIT = CONFIG.y_limit
Y_START = CONFIG.y_start
INITIAL_DIRECTION = CONFIG.initial_direction
EPS = CONFIG.eps
SURFACE_EPS = CONFIG.surface_eps
MAX_INTERNAL_REFLECTIONS = CONFIG.max_internal_reflections


def trace_ray(origin, direction, center, radius, n_medium, n_particle):
    return _trace_ray(
        origin=origin,
        direction=direction,
        center=center,
        radius=radius,
        n_medium=n_medium,
        n_particle=n_particle,
        x_limit=CONFIG.x_limit,
        y_limit=CONFIG.y_limit,
        eps=CONFIG.eps,
        surface_eps=CONFIG.surface_eps,
        max_internal_reflections=CONFIG.max_internal_reflections,
    )


if __name__ == "__main__":
    main()
