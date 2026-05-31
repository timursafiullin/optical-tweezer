import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle
from matplotlib.widgets import CheckButtons, Slider

from .config import CONFIG, SimulationConfig
from .geometry import normalize
from .optics import (
    gaussian_visual_weight,
    segment,
    trace_ray,
)
from .physics import rayleigh_force_components


class OpticalTweezerApp:
    def __init__(self, config: SimulationConfig = CONFIG):
        self.config = config
        self.dynamic_artists = []

        self.fig, self.ax = plt.subplots(figsize=(11.5, 8.2))
        self.fig.subplots_adjust(left=0.08, right=0.98, bottom=0.48, top=0.91)

        self._build_controls()
        self._configure_plot_axes()
        self.fig.canvas.mpl_connect("resize_event", self._on_resize)
        self.update_lens_slider_visibility()
        self.draw_scene()

    def show(self):
        plt.show()

    def _configure_plot_axes(self):
        c = self.config
        self.ax.set_facecolor("#f7fbff")
        self._lock_axes_geometry()
        self.ax.set_xlabel(r"$x$")
        self.ax.set_ylabel(r"$y$")
        self.ax.grid(True, color="#c9d6df", alpha=0.55, lw=0.8)

    def _lock_axes_geometry(self):
        c = self.config
        self.ax.set_xlim(-c.x_limit, c.x_limit)
        self.ax.set_ylim(-c.y_limit, c.y_limit)
        self.ax.set_aspect("equal", adjustable="box")
        self.ax.set_box_aspect(c.y_limit / c.x_limit)

    def _on_resize(self, _event):
        self._lock_axes_geometry()

    def _build_controls(self):
        c = self.config

        self.options_axis = self.fig.add_axes([0.04, 0.09, 0.16, 0.13])
        self.x_shift_axis = self.fig.add_axes([0.28, 0.39, 0.60, 0.028])
        self.d_axis = self.fig.add_axes([0.28, 0.345, 0.60, 0.028])
        self.radius_axis = self.fig.add_axes([0.28, 0.30, 0.60, 0.028])
        self.n_particle_axis = self.fig.add_axes([0.28, 0.255, 0.60, 0.028])
        self.n_medium_axis = self.fig.add_axes([0.28, 0.21, 0.60, 0.028])
        self.lens_distance_axis = self.fig.add_axes([0.28, 0.145, 0.60, 0.028])
        self.lens_width_axis = self.fig.add_axes([0.28, 0.10, 0.60, 0.028])
        self.focal_distance_axis = self.fig.add_axes([0.28, 0.055, 0.60, 0.028])

        self.options_check = CheckButtons(
            ax=self.options_axis,
            labels=[r"Гауссов $I(x)$", "Линза"],
            actives=[False, False],
        )
        self.options_axis.set_title("Режимы", fontsize=10)

        self.x_shift_slider = Slider(
            ax=self.x_shift_axis,
            label=r"$x_0$",
            valmin=-3.0 * c.base_radius,
            valmax=3.0 * c.base_radius,
            valinit=c.initial_x_shift,
        )
        self.d_slider = Slider(
            ax=self.d_axis,
            label=r"$d$",
            valmin=0.8 * c.base_radius,
            valmax=3.0 * c.base_radius,
            valinit=c.initial_d,
        )
        self.radius_slider = Slider(
            ax=self.radius_axis,
            label=r"$R$",
            valmin=0.35 * c.base_radius,
            valmax=1.8 * c.base_radius,
            valinit=c.initial_radius,
        )
        self.n_particle_slider = Slider(
            ax=self.n_particle_axis,
            label=r"$n_\mathrm{ч}$",
            valmin=1.0,
            valmax=2.2,
            valinit=c.initial_n_particle,
        )
        self.n_medium_slider = Slider(
            ax=self.n_medium_axis,
            label=r"$n_\mathrm{ср}$",
            valmin=1.0,
            valmax=1.8,
            valinit=c.n_medium_default,
        )
        self.lens_distance_slider = Slider(
            ax=self.lens_distance_axis,
            label=r"$L$ до линзы",
            valmin=0.9 * c.base_radius,
            valmax=2.75 * c.base_radius,
            valinit=c.initial_lens_distance,
        )
        self.lens_width_slider = Slider(
            ax=self.lens_width_axis,
            label=r"$w$ линзы",
            valmin=0.45 * c.base_radius,
            valmax=3.6 * c.base_radius,
            valinit=c.initial_lens_half_width,
        )
        self.focal_distance_slider = Slider(
            ax=self.focal_distance_axis,
            label=r"$f$ фокус",
            valmin=0.45 * c.base_radius,
            valmax=4.6 * c.base_radius,
            valinit=c.initial_focal_distance,
        )

        sliders = (
            self.x_shift_slider,
            self.d_slider,
            self.radius_slider,
            self.n_particle_slider,
            self.n_medium_slider,
            self.lens_distance_slider,
            self.lens_width_slider,
            self.focal_distance_slider,
        )
        for slider in sliders:
            slider.on_changed(self.update)
        self.options_check.on_clicked(self.update)

    def options_state(self):
        gaussian_enabled, lens_enabled = self.options_check.get_status()
        return bool(gaussian_enabled), bool(lens_enabled)

    def update_lens_slider_visibility(self):
        _, lens_enabled = self.options_state()
        self.lens_distance_axis.set_visible(lens_enabled)
        self.lens_width_axis.set_visible(lens_enabled)
        self.focal_distance_axis.set_visible(lens_enabled)

    def update(self, _=None):
        self.update_lens_slider_visibility()
        self.draw_scene()
        self.fig.canvas.draw_idle()

    def _remember(self, artists):
        if isinstance(artists, (list, tuple)):
            self.dynamic_artists.extend(artists)
        else:
            self.dynamic_artists.append(artists)
        return artists

    def _clear_dynamic_artists(self):
        for artist in self.dynamic_artists:
            try:
                artist.remove()
            except ValueError:
                pass
        self.dynamic_artists.clear()

    def draw_scene(self):
        c = self.config
        self._clear_dynamic_artists()

        gaussian_enabled, lens_enabled = self.options_state()
        radius = float(self.radius_slider.val)
        d = float(self.d_slider.val)
        raw_x_shift = float(self.x_shift_slider.val)
        x_shift = float(np.clip(raw_x_shift, -d, d))
        n_particle = float(self.n_particle_slider.val)
        n_medium = float(self.n_medium_slider.val)

        center = np.array([x_shift, 0.0])
        requested_lens_distance = float(self.lens_distance_slider.val)
        lens_distance = max(requested_lens_distance, radius + 0.25 * c.base_radius)
        lens_y = center[1] + lens_distance
        lens_half_width = float(self.lens_width_slider.val)
        focal_distance = float(self.focal_distance_slider.val)
        focus_point = np.array([0.0, lens_y - focal_distance])

        self._draw_beam_profile(
            d=d,
            gaussian_enabled=gaussian_enabled,
            lens_enabled=lens_enabled,
            lens_y=lens_y,
            lens_half_width=lens_half_width,
            focus_point=focus_point,
        )
        if lens_enabled:
            self._draw_lens(lens_y, lens_half_width)
            self._draw_focus_marker(focus_point)

        particle = Circle(
            center,
            radius,
            facecolor="#5dade2",
            edgecolor="#eef5f8",
            lw=2.2,
            alpha=0.42,
            zorder=3,
        )
        self._remember(self.ax.add_patch(particle))
        self._remember(
            self.ax.scatter([center[0]], [center[1]], s=16, color="#1b4965", zorder=7)
        )

        ray_positions = np.linspace(
            -c.ray_span_fraction * d,
            c.ray_span_fraction * d,
            c.ray_count,
        )
        for x in ray_positions:
            self._draw_and_trace_ray(
                x=x,
                d=d,
                center=center,
                radius=radius,
                n_medium=n_medium,
                n_particle=n_particle,
                gaussian_enabled=gaussian_enabled,
                lens_enabled=lens_enabled,
                lens_y=lens_y,
                lens_half_width=lens_half_width,
                focus_point=focus_point,
            )

        physical_forces = rayleigh_force_components(
            position=center,
            radius=radius,
            n_medium=n_medium,
            n_particle=n_particle,
            d=d,
            gaussian_enabled=gaussian_enabled,
            lens_enabled=lens_enabled,
            lens_y=lens_y,
            lens_half_width=lens_half_width,
            focus_point=focus_point,
            wavelength=c.physical_wavelength,
            gradient_gain=c.gradient_force_gain,
            radiation_pressure_gain=c.radiation_pressure_force_gain,
            eps=c.eps,
        )
        self._draw_force_components(center, physical_forces, radius)
        self._update_title(
            x_shift=x_shift,
            raw_x_shift=raw_x_shift,
            d=d,
            radius=radius,
            n_particle=n_particle,
            n_medium=n_medium,
            gaussian_enabled=gaussian_enabled,
            lens_enabled=lens_enabled,
            requested_lens_distance=requested_lens_distance,
            lens_distance=lens_distance,
            lens_half_width=lens_half_width,
            focal_distance=focal_distance,
        )
        self._lock_axes_geometry()

    def _draw_and_trace_ray(
        self,
        x,
        d,
        center,
        radius,
        n_medium,
        n_particle,
        gaussian_enabled,
        lens_enabled,
        lens_y,
        lens_half_width,
        focus_point,
    ):
        c = self.config
        source_origin = np.array([x, c.y_start])
        visual_weight = gaussian_visual_weight(x, d, gaussian_enabled, c.eps)

        if lens_enabled:
            lens_point = np.array([x, lens_y])
            self._draw_ray_segment(
                segment(source_origin, lens_point, "before_lens"),
                visual_weight,
            )
            origin = lens_point
            if abs(x) <= lens_half_width + c.eps:
                incident_direction = normalize(focus_point - lens_point, c.eps)
            else:
                incident_direction = c.initial_direction
        else:
            origin = source_origin
            incident_direction = c.initial_direction

        traced = trace_ray(
            origin=origin,
            direction=incident_direction,
            center=center,
            radius=radius,
            n_medium=n_medium,
            n_particle=n_particle,
            x_limit=c.x_limit,
            y_limit=c.y_limit,
            eps=c.eps,
            surface_eps=c.surface_eps,
            max_internal_reflections=c.max_internal_reflections,
        )

        for item in traced.segments:
            self._draw_ray_segment(item, visual_weight)

        for point in traced.tir_points:
            self._remember(
                self.ax.scatter([point[0]], [point[1]], s=22, color="#7b2cbf", zorder=9)
            )
            self._remember(
                self.ax.text(
                    point[0] + 0.07,
                    point[1] + 0.07,
                    "ПВО",
                    color="#5a189a",
                    fontsize=9,
                    weight="bold",
                    zorder=10,
                )
            )

    def _draw_beam_profile(
        self,
        d,
        gaussian_enabled,
        lens_enabled=False,
        lens_y=None,
        lens_half_width=None,
        focus_point=None,
    ):
        c = self.config
        upper_y_min = lens_y if lens_enabled else -c.y_limit

        if gaussian_enabled:
            xs = np.linspace(-d, d, 180)
            alpha = 0.04 + 0.28 * np.exp(-2.0 * xs * xs / (d * d))
            image = np.zeros((2, xs.size, 4))
            image[:, :, 0] = 1.0
            image[:, :, 1] = 0.76
            image[:, :, 2] = 0.18
            image[:, :, 3] = alpha
            self._remember(
                self.ax.imshow(
                    image,
                    extent=[-d, d, upper_y_min, c.y_limit],
                    origin="lower",
                    aspect="equal",
                    interpolation="bicubic",
                    zorder=0,
                )
            )
        else:
            self._remember(
                self.ax.fill_between(
                    [-d, d],
                    upper_y_min,
                    c.y_limit,
                    color="#ffd166",
                    alpha=0.22,
                    zorder=0,
                )
            )

        if lens_enabled:
            aperture = min(abs(d), abs(lens_half_width))
            self._draw_focused_beam_after_lens(
                aperture=aperture,
                lens_y=lens_y,
                focus_point=focus_point,
                gaussian_enabled=gaussian_enabled,
            )

        self._remember(
            self.ax.plot([-d, -d], [-c.y_limit, c.y_limit], color="#b08900", lw=1.0, alpha=0.8)
        )
        self._remember(
            self.ax.plot([d, d], [-c.y_limit, c.y_limit], color="#b08900", lw=1.0, alpha=0.8)
        )
        self._remember(
            self.ax.text(-d, c.y_limit * 0.96, r"$x=-d$", color="#8a6d00", ha="right", va="top")
        )
        self._remember(
            self.ax.text(d, c.y_limit * 0.96, r"$x=+d$", color="#8a6d00", ha="left", va="top")
        )

    def _draw_focused_beam_after_lens(
        self,
        aperture,
        lens_y,
        focus_point,
        gaussian_enabled,
    ):
        c = self.config
        if aperture < c.eps:
            return

        focus_y = float(focus_point[1])
        if abs(focus_y - lens_y) < c.eps:
            lower_alpha = 0.18 if gaussian_enabled else 0.20
            self._remember(
                self.ax.fill_between(
                    [-aperture, aperture],
                    -c.y_limit,
                    lens_y,
                    color="#ffd166",
                    alpha=lower_alpha,
                    zorder=0.5,
                )
            )
            return

        ys = np.linspace(lens_y, -c.y_limit, 260)
        left_boundary = -aperture + (ys - lens_y) * (focus_point[0] + aperture) / (
            focus_y - lens_y
        )
        right_boundary = aperture + (ys - lens_y) * (focus_point[0] - aperture) / (
            focus_y - lens_y
        )
        x_left = np.minimum(left_boundary, right_boundary)
        x_right = np.maximum(left_boundary, right_boundary)
        x_left = np.clip(x_left, -c.x_limit, c.x_limit)
        x_right = np.clip(x_right, -c.x_limit, c.x_limit)

        alpha = 0.18 if gaussian_enabled else 0.20
        self._remember(
            self.ax.fill_betweenx(
                ys,
                x_left,
                x_right,
                color="#ffd166",
                alpha=alpha,
                zorder=0.5,
            )
        )

    def _draw_lens(self, lens_y, lens_half_width):
        c = self.config
        lens_thickness = 0.13 * c.base_radius
        xs = np.linspace(-lens_half_width, lens_half_width, 140)
        profile = lens_thickness * (1.0 - (xs / lens_half_width) ** 2)
        upper = lens_y + 0.03 * c.base_radius + profile
        lower = lens_y - 0.03 * c.base_radius - profile

        self._remember(
            self.ax.fill_between(
                xs,
                lower,
                upper,
                color="#9dd9f3",
                alpha=0.55,
                edgecolor="#2c7da0",
                linewidth=1.2,
                zorder=2,
            )
        )
        self._remember(
            self.ax.plot(
                [-lens_half_width, lens_half_width],
                [lens_y, lens_y],
                color="#2c7da0",
                lw=1.0,
                alpha=0.8,
                zorder=3,
            )
        )
        self._remember(
            self.ax.text(
                lens_half_width + 0.08,
                lens_y,
                "линза",
                color="#215f75",
                va="center",
                ha="left",
                fontsize=10,
            )
        )

    def _draw_focus_marker(self, focus_point):
        self._remember(
            self.ax.scatter(
                [focus_point[0]],
                [focus_point[1]],
                s=42,
                marker="x",
                color="#005f73",
                linewidths=1.8,
                zorder=8,
            )
        )
        self._remember(
            self.ax.text(
                focus_point[0] + 0.08,
                focus_point[1] - 0.08,
                r"$z_f$",
                color="#005f73",
                ha="left",
                va="top",
                fontsize=10,
                zorder=9,
            )
        )

    def _draw_ray_segment(self, item, weight=1.0):
        styles = {
            "before_lens": {"color": "#d00000", "lw": 1.05, "ls": "-"},
            "straight": {"color": "#d00000", "lw": 1.25, "ls": "-"},
            "incident": {"color": "#d00000", "lw": 1.25, "ls": "-"},
            "inside": {"color": "#ff7a00", "lw": 1.35, "ls": "-"},
            "outgoing": {"color": "#d00000", "lw": 1.25, "ls": "-"},
            "tir_reflection": {"color": "#7b2cbf", "lw": 1.15, "ls": "--"},
            "internal_fallback": {"color": "#7b2cbf", "lw": 1.15, "ls": "--"},
        }
        style = styles[item.kind]
        visible_weight = float(np.clip(weight, 0.15, 1.0))
        linewidth = style["lw"] * (0.45 + 0.55 * visible_weight)
        alpha = 0.34 + 0.66 * visible_weight

        self._remember(
            self.ax.plot(
                [item.start[0], item.end[0]],
                [item.start[1], item.end[1]],
                color=style["color"],
                lw=linewidth,
                ls=style["ls"],
                alpha=alpha,
                solid_capstyle="round",
                zorder=5,
            )
        )
        self._draw_direction_arrow(item.start, item.end, style["color"], linewidth, alpha)

    def _draw_direction_arrow(self, start, end, color, linewidth, alpha=1.0):
        c = self.config
        start = np.asarray(start, dtype=float)
        end = np.asarray(end, dtype=float)
        delta = end - start
        length = np.linalg.norm(delta)

        if length < 0.18 * c.base_radius:
            return

        annotation = self.ax.annotate(
            "",
            xy=start + 0.58 * delta,
            xytext=start + 0.45 * delta,
            arrowprops={
                "arrowstyle": "-|>",
                "color": color,
                "lw": linewidth,
                "alpha": alpha,
                "mutation_scale": 8,
                "shrinkA": 0,
                "shrinkB": 0,
            },
        )
        self._remember(annotation)

    def _draw_force_components(self, center, forces, radius):
        center = np.asarray(center, dtype=float)
        components = (
            (
                forces.gradient,
                "#2563eb",
                r"$\vec F_\nabla$",
                np.array([0.06, 0.10]),
                8,
                1.55,
            ),
            (
                forces.radiation_pressure,
                "#c2410c",
                r"$\vec F_\mathrm{рас}$",
                np.array([0.06, -0.16]),
                9,
                1.55,
            ),
            (
                forces.total,
                "#138a72",
                r"$\vec F_\Sigma$",
                np.array([0.10, 0.08]),
                10,
                2.05,
            ),
        )
        max_magnitude = max(float(np.linalg.norm(vector)) for vector, *_ in components)

        if max_magnitude < 1.0e-7:
            self._remember(
                self.ax.text(
                    0.985,
                    0.93,
                    r"$F_\nabla \approx F_\mathrm{рас} \approx 0$",
                    transform=self.ax.transAxes,
                    ha="right",
                    va="top",
                    fontsize=10,
                    color="#1f7a69",
                    bbox={"boxstyle": "round,pad=0.25", "fc": "white", "ec": "#b8d8d2"},
                )
            )
            return

        for vector, color, label, label_shift, zorder, linewidth in components:
            self._draw_force_component_arrow(
                center=center,
                force_vector=vector,
                force_reference=self.config.force_arrow_reference,
                radius=radius,
                color=color,
                label=label,
                label_shift=label_shift,
                zorder=zorder,
                linewidth=linewidth,
            )

        self._remember(
            self.ax.text(
                0.985,
                0.93,
                (
                    rf"$I={forces.intensity:.3f}$" + "\n"
                    rf"$F_\nabla$ ({forces.gradient[0]:+.3f}, {forces.gradient[1]:+.3f})"
                    + "\n"
                    rf"$F_\mathrm{{рас}}$ ({forces.radiation_pressure[0]:+.3f}, "
                    rf"{forces.radiation_pressure[1]:+.3f})"
                    + "\n"
                    rf"$F_\Sigma$ ({forces.total[0]:+.3f}, {forces.total[1]:+.3f})"
                ),
                transform=self.ax.transAxes,
                ha="right",
                va="top",
                fontsize=8.6,
                color="#12312b",
                linespacing=1.25,
                bbox={"boxstyle": "round,pad=0.28", "fc": "white", "ec": "#b8d8d2"},
            )
        )

    def _draw_force_component_arrow(
        self,
        center,
        force_vector,
        force_reference,
        radius,
        color,
        label,
        label_shift,
        zorder,
        linewidth,
    ):
        magnitude = float(np.linalg.norm(force_vector))
        if magnitude < 1.0e-7:
            return

        direction = force_vector / magnitude
        scaled_length = 0.82 * magnitude / max(force_reference, 1.0e-10)
        arrow_length = radius * min(0.82, max(0.08, scaled_length))
        visible_vector = direction * arrow_length
        arrow_end = center + visible_vector

        self._remember(
            self.ax.annotate(
                "",
                xy=arrow_end,
                xytext=center,
                arrowprops={
                    "arrowstyle": "->",
                    "color": color,
                    "lw": linewidth,
                    "mutation_scale": 11,
                    "shrinkA": 0,
                    "shrinkB": 0,
                },
                zorder=8,
            )
        )

        self._remember(
            self.ax.text(
                arrow_end[0] + label_shift[0] * radius,
                arrow_end[1] + label_shift[1] * radius,
                label,
                ha="left",
                va="center",
                fontsize=9,
                color=color,
                weight="bold",
                zorder=zorder + 1,
            )
        )

    def _update_title(
        self,
        x_shift,
        raw_x_shift,
        d,
        radius,
        n_particle,
        n_medium,
        gaussian_enabled,
        lens_enabled,
        requested_lens_distance,
        lens_distance,
        lens_half_width,
        focal_distance,
    ):
        x_clipped_note = (
            r" ($x_0$ ограничен)" if abs(raw_x_shift - x_shift) > 1.0e-9 else ""
        )
        lens_clipped_note = (
            r" ($L$ ограничено)"
            if lens_enabled and abs(requested_lens_distance - lens_distance) > 1.0e-9
            else ""
        )
        mode_parts = []
        if gaussian_enabled:
            mode_parts.append("гауссов профиль")
        if lens_enabled:
            mode_parts.append(
                rf"линза: $L={lens_distance:.2f}$, $w={lens_half_width:.2f}$, "
                rf"$f={focal_distance:.2f}$"
            )
        mode_text = "; ".join(mode_parts) if mode_parts else "параллельные равные лучи"

        self.ax.set_title(
            "Оптическая ловушка в 2D: "
            rf"$x_0={x_shift:+.2f}$, $d={d:.2f}$, $R={radius:.2f}$, "
            rf"$n_\mathrm{{ч}}={n_particle:.2f}$, $n_\mathrm{{ср}}={n_medium:.2f}$; "
            f"{mode_text}{x_clipped_note}{lens_clipped_note}"
        )


def main():
    app = OpticalTweezerApp()
    app.show()
