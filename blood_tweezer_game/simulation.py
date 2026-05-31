import math
import random
from dataclasses import dataclass, field

from .config import CONFIG, GameConfig


@dataclass(frozen=True)
class ParticleKind:
    code: str
    label: str
    refractive_index: float
    density_factor: float
    radius_min_um: float
    radius_max_um: float
    fill: str
    rim: str
    core: str
    count: int
    score_value: int
    is_target: bool


PARTICLE_KINDS = (
    ParticleKind(
        code="rbc",
        label="эритроцит",
        refractive_index=1.397,
        density_factor=1.10,
        radius_min_um=3.0,
        radius_max_um=4.1,
        fill="#d94b50",
        rim="#8e1f33",
        core="#ff9295",
        count=18,
        score_value=CONFIG.target_score,
        is_target=True,
    ),
    ParticleKind(
        code="platelet",
        label="тромбоцит",
        refractive_index=1.370,
        density_factor=0.95,
        radius_min_um=0.9,
        radius_max_um=1.55,
        fill="#c58bd6",
        rim="#7f4b91",
        core="#e2b6ee",
        count=12,
        score_value=CONFIG.non_target_score,
        is_target=False,
    ),
    ParticleKind(
        code="white_cell",
        label="лейкоцит",
        refractive_index=1.365,
        density_factor=1.04,
        radius_min_um=5.7,
        radius_max_um=7.1,
        fill="#d9eef5",
        rim="#8bb6c5",
        core="#8e6ab8",
        count=2,
        score_value=CONFIG.non_target_score,
        is_target=False,
    ),
    ParticleKind(
        code="lipid",
        label="липидная капля",
        refractive_index=1.462,
        density_factor=0.86,
        radius_min_um=1.7,
        radius_max_um=2.8,
        fill="#f0cf63",
        rim="#b98c20",
        core="#fff0a6",
        count=6,
        score_value=CONFIG.non_target_score,
        is_target=False,
    ),
    ParticleKind(
        code="vesicle",
        label="везикула",
        refractive_index=1.342,
        density_factor=0.72,
        radius_min_um=1.4,
        radius_max_um=2.4,
        fill="#74c9c6",
        rim="#2f8d8a",
        core="#c5fffb",
        count=7,
        score_value=CONFIG.non_target_score,
        is_target=False,
    ),
)


@dataclass(frozen=True)
class ControlState:
    n_medium: float
    beam_diameter_um: float
    laser_power_mw: float
    viscosity: float
    brownian_enabled: bool


@dataclass(frozen=True)
class ForceInfo:
    intensity: float
    gradient_x: float
    gradient_y: float
    scattering_x: float
    scattering_y: float
    total_x: float
    total_y: float

    @property
    def magnitude(self) -> float:
        return math.hypot(self.total_x, self.total_y)


@dataclass
class Particle:
    uid: int
    kind: ParticleKind
    x: float
    y: float
    radius_um: float
    vx: float
    vy: float
    angle: float
    angular_velocity: float
    capture_seconds: float = 0.0
    captured: bool = False
    flash_seconds: float = 0.0
    mass: float = field(init=False)

    def __post_init__(self) -> None:
        area = math.pi * self.radius_um * self.radius_um
        self.mass = max(0.12, area * self.kind.density_factor)

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)


def contrast_factor(n_particle: float, n_medium: float) -> float:
    safe_medium = max(1.0e-6, n_medium)
    m = n_particle / safe_medium
    m2 = m * m
    return (m2 - 1.0) / (m2 + 2.0)


class TweezerWorld:
    def __init__(self, config: GameConfig = CONFIG) -> None:
        self.config = config
        self.rng = random.Random(config.random_seed)
        self.particles: list[Particle] = []
        self.force_by_uid: dict[int, ForceInfo] = {}
        self.score = 0
        self.captured_targets = 0
        self.captured_total = 0
        self.elapsed_seconds = 0.0
        self._next_uid = 1
        self.reset()

    def reset(self) -> None:
        self.rng.seed(self.config.random_seed)
        self.particles.clear()
        self.force_by_uid.clear()
        self.score = 0
        self.captured_targets = 0
        self.captured_total = 0
        self.elapsed_seconds = 0.0
        self._next_uid = 1
        for kind in PARTICLE_KINDS:
            for _ in range(kind.count):
                self.particles.append(self._make_particle(kind))

    def _make_particle(self, kind: ParticleKind) -> Particle:
        radius = self.rng.uniform(kind.radius_min_um, kind.radius_max_um)
        x, y = self._find_free_position(radius)
        speed = self.rng.uniform(0.6, 4.5)
        direction = self.rng.uniform(0.0, 2.0 * math.pi)
        return Particle(
            uid=self._consume_uid(),
            kind=kind,
            x=x,
            y=y,
            radius_um=radius,
            vx=math.cos(direction) * speed + self.config.background_flow_um_s,
            vy=math.sin(direction) * speed * 0.45,
            angle=self.rng.uniform(0.0, 2.0 * math.pi),
            angular_velocity=self.rng.uniform(-1.4, 1.4),
        )

    def _consume_uid(self) -> int:
        uid = self._next_uid
        self._next_uid += 1
        return uid

    def _find_free_position(self, radius: float) -> tuple[float, float]:
        margin = radius + 2.0
        for _ in range(900):
            x = self.rng.uniform(margin, self.config.world_width_um - margin)
            y = self.rng.uniform(margin, self.config.world_height_um - margin)
            if self._has_room(x, y, radius):
                return x, y
        return (
            self.rng.uniform(margin, self.config.world_width_um - margin),
            self.rng.uniform(margin, self.config.world_height_um - margin),
        )

    def _has_room(self, x: float, y: float, radius: float) -> bool:
        for particle in self.particles:
            min_distance = radius + particle.radius_um + 0.55
            if (particle.x - x) ** 2 + (particle.y - y) ** 2 < min_distance * min_distance:
                return False
        return True

    def step(
        self,
        dt: float,
        controls: ControlState,
        laser_position: tuple[float, float] | None,
    ) -> None:
        dt = max(0.0, min(self.config.max_dt_seconds, dt))
        self.elapsed_seconds += dt
        self.force_by_uid.clear()

        for particle in self.particles:
            optical = self._optical_force(particle, controls, laser_position)
            total_x = optical.total_x
            total_y = optical.total_y

            flow_vx = self.config.background_flow_um_s
            drag_scale = self.config.drag_gain * controls.viscosity * particle.radius_um
            total_x += -drag_scale * (particle.vx - flow_vx)
            total_y += -drag_scale * particle.vy

            if controls.brownian_enabled:
                jitter = self.config.brownian_force_gain / max(0.65, particle.radius_um)
                jitter *= math.sqrt(max(0.1, controls.viscosity))
                total_x += self.rng.gauss(0.0, jitter)
                total_y += self.rng.gauss(0.0, jitter)

            particle.vx += (total_x / particle.mass) * dt
            particle.vy += (total_y / particle.mass) * dt
            self._limit_speed(particle)

        for particle in self.particles:
            particle.x += particle.vx * dt
            particle.y += particle.vy * dt
            particle.angle += particle.angular_velocity * dt
            particle.flash_seconds = max(0.0, particle.flash_seconds - dt)

        self._resolve_collisions()
        self._resolve_walls()
        self._update_capture_state(dt, controls, laser_position)

    def _optical_force(
        self,
        particle: Particle,
        controls: ControlState,
        laser_position: tuple[float, float] | None,
    ) -> ForceInfo:
        if laser_position is None:
            force = ForceInfo(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
            self.force_by_uid[particle.uid] = force
            return force

        waist = max(0.1, controls.beam_diameter_um * 0.5)
        dx = particle.x - laser_position[0]
        dy = particle.y - laser_position[1]
        distance2 = dx * dx + dy * dy
        waist2 = waist * waist
        intensity = math.exp(-2.0 * distance2 / waist2)
        power_norm = controls.laser_power_mw / 100.0

        grad_i_x = intensity * (-4.0 * dx / waist2)
        grad_i_y = intensity * (-4.0 * dy / waist2)
        contrast = contrast_factor(particle.kind.refractive_index, controls.n_medium)
        polarizability = (particle.radius_um**3) * contrast

        gradient_x = (
            self.config.gradient_force_gain
            * power_norm
            * polarizability
            * grad_i_x
        )
        gradient_y = (
            self.config.gradient_force_gain
            * power_norm
            * polarizability
            * grad_i_y
        )

        scattering_mag = (
            self.config.scattering_force_gain
            * power_norm
            * (particle.radius_um**6)
            * contrast
            * contrast
            * intensity
        )
        scattering_x = 0.0
        scattering_y = scattering_mag

        force = ForceInfo(
            intensity=float(intensity),
            gradient_x=gradient_x,
            gradient_y=gradient_y,
            scattering_x=scattering_x,
            scattering_y=scattering_y,
            total_x=gradient_x + scattering_x,
            total_y=gradient_y + scattering_y,
        )
        self.force_by_uid[particle.uid] = force
        return force

    def _limit_speed(self, particle: Particle) -> None:
        speed = particle.speed
        if speed <= self.config.max_speed_um_s:
            return
        scale = self.config.max_speed_um_s / speed
        particle.vx *= scale
        particle.vy *= scale

    def _resolve_collisions(self) -> None:
        count = len(self.particles)
        for i in range(count):
            a = self.particles[i]
            for j in range(i + 1, count):
                b = self.particles[j]
                dx = b.x - a.x
                dy = b.y - a.y
                distance2 = dx * dx + dy * dy
                min_distance = a.radius_um + b.radius_um
                if distance2 >= min_distance * min_distance:
                    continue

                distance = math.sqrt(distance2) if distance2 > 1.0e-10 else 1.0
                nx = dx / distance
                ny = dy / distance
                overlap = min_distance - distance

                inv_mass_a = 1.0 / a.mass
                inv_mass_b = 1.0 / b.mass
                inv_sum = inv_mass_a + inv_mass_b
                a.x -= nx * overlap * inv_mass_a / inv_sum
                a.y -= ny * overlap * inv_mass_a / inv_sum
                b.x += nx * overlap * inv_mass_b / inv_sum
                b.y += ny * overlap * inv_mass_b / inv_sum

                rvx = b.vx - a.vx
                rvy = b.vy - a.vy
                normal_speed = rvx * nx + rvy * ny
                if normal_speed >= 0.0:
                    continue
                restitution = 0.18
                impulse = -(1.0 + restitution) * normal_speed / inv_sum
                impulse_x = impulse * nx
                impulse_y = impulse * ny
                a.vx -= impulse_x * inv_mass_a
                a.vy -= impulse_y * inv_mass_a
                b.vx += impulse_x * inv_mass_b
                b.vy += impulse_y * inv_mass_b

    def _resolve_walls(self) -> None:
        damping = 0.52
        for particle in self.particles:
            r = particle.radius_um
            if particle.x < r:
                particle.x = r
                particle.vx = abs(particle.vx) * damping
            elif particle.x > self.config.world_width_um - r:
                particle.x = self.config.world_width_um - r
                particle.vx = -abs(particle.vx) * damping

            if particle.y < r:
                particle.y = r
                particle.vy = abs(particle.vy) * damping
            elif particle.y > self.config.world_height_um - r:
                particle.y = self.config.world_height_um - r
                particle.vy = -abs(particle.vy) * damping

    def _update_capture_state(
        self,
        dt: float,
        controls: ControlState,
        laser_position: tuple[float, float] | None,
    ) -> None:
        if laser_position is None:
            for particle in self.particles:
                particle.capture_seconds = max(0.0, particle.capture_seconds - 1.8 * dt)
            return

        capture_radius = max(
            0.9,
            controls.beam_diameter_um * self.config.capture_core_fraction,
        )
        for particle in self.particles:
            dx = particle.x - laser_position[0]
            dy = particle.y - laser_position[1]
            in_core = math.hypot(dx, dy) <= capture_radius + 0.18 * particle.radius_um
            slow_enough = particle.speed <= self.config.capture_speed_limit_um_s
            if in_core and slow_enough:
                particle.capture_seconds += dt
            else:
                particle.capture_seconds = max(0.0, particle.capture_seconds - 1.2 * dt)

            if particle.captured:
                continue

            if particle.capture_seconds >= self.config.capture_hold_seconds:
                particle.captured = True
                particle.flash_seconds = 0.7
                self.captured_total += 1
                if particle.kind.is_target:
                    self.captured_targets += 1
                self.score += particle.kind.score_value

    def nearest_particle(
        self,
        position: tuple[float, float] | None,
    ) -> tuple[Particle | None, ForceInfo | None, float]:
        if position is None or not self.particles:
            return None, None, 0.0

        best_particle = min(
            self.particles,
            key=lambda particle: (particle.x - position[0]) ** 2
            + (particle.y - position[1]) ** 2,
        )
        distance = math.hypot(best_particle.x - position[0], best_particle.y - position[1])
        return best_particle, self.force_by_uid.get(best_particle.uid), distance
