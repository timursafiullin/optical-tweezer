import math
import time
import tkinter as tk
from tkinter import ttk

from .config import CONFIG, GameConfig
from .simulation import ControlState, ForceInfo, Particle, TweezerWorld, contrast_factor


class BloodTweezerGameApp:
    def __init__(self, config: GameConfig = CONFIG) -> None:
        self.config = config
        self.world = TweezerWorld(config)
        self.root = tk.Tk()
        self.root.title("Оптический пинцет: кровь и клетки")
        self.root.geometry(f"{config.window_width}x{config.window_height}")
        self.root.minsize(1080, 700)

        self.laser_position_um: tuple[float, float] | None = None
        self.last_frame_time = time.perf_counter()
        self.paused = False
        self._background_particles = self._make_background_particles()

        self.medium_n = tk.DoubleVar(value=config.medium_n_default)
        self.beam_diameter = tk.DoubleVar(value=config.beam_diameter_default_um)
        self.laser_power = tk.DoubleVar(value=config.laser_power_default_mw)
        self.viscosity = tk.DoubleVar(value=config.viscosity_default)
        self.brownian_enabled = tk.BooleanVar(value=True)
        self.force_arrows_enabled = tk.BooleanVar(value=True)
        self.labels_enabled = tk.BooleanVar(value=True)

        self.status_text = tk.StringVar()
        self.readout_text = tk.StringVar()
        self.pause_button_text = tk.StringVar(value="Пауза")

        self._configure_style()
        self._build_layout()
        self._bind_events()
        self._tick()

    def run(self) -> None:
        self.root.mainloop()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Root.TFrame", background="#edf5f4")
        style.configure("CanvasShell.TFrame", background="#c9dddc")
        style.configure("Panel.TFrame", background="#f5f7f8")
        style.configure(
            "Title.TLabel",
            background="#f5f7f8",
            foreground="#12333a",
            font=("Segoe UI", 16, "bold"),
        )
        style.configure(
            "Body.TLabel",
            background="#f5f7f8",
            foreground="#284b53",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Metric.TLabel",
            background="#f5f7f8",
            foreground="#10323a",
            font=("Segoe UI", 10, "bold"),
        )
        style.configure("TCheckbutton", background="#f5f7f8", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=(10, 7))

    def _build_layout(self) -> None:
        self.root.configure(background="#edf5f4")
        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=0)
        self.root.rowconfigure(0, weight=1)

        canvas_shell = ttk.Frame(self.root, style="CanvasShell.TFrame", padding=10)
        canvas_shell.grid(row=0, column=0, sticky="nsew")
        canvas_shell.rowconfigure(0, weight=1)
        canvas_shell.rowconfigure(1, weight=0)
        canvas_shell.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            canvas_shell,
            background="#dff5f2",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")

        status_bar = ttk.Frame(canvas_shell, style="CanvasShell.TFrame", padding=(4, 8, 4, 0))
        status_bar.grid(row=1, column=0, sticky="ew")
        status_bar.columnconfigure(0, weight=1)
        ttk.Label(
            status_bar,
            textvariable=self.status_text,
            background="#c9dddc",
            foreground="#17393d",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w")

        panel = ttk.Frame(self.root, style="Panel.TFrame", padding=(18, 18, 18, 16))
        panel.grid(row=0, column=1, sticky="ns")
        panel.configure(width=self.config.sidebar_width)
        panel.grid_propagate(False)

        ttk.Label(panel, text="Лабораторная ловушка", style="Title.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        ttk.Label(
            panel,
            text=(
                "Удерживайте лучом эритроциты в ярком центре. "
                "Сила зависит от Gaussian intensity, размера и n частицы."
            ),
            style="Body.TLabel",
            wraplength=self.config.sidebar_width - 34,
        ).grid(row=1, column=0, sticky="ew", pady=(0, 14))

        controls = ttk.Frame(panel, style="Panel.TFrame")
        controls.grid(row=2, column=0, sticky="ew")
        controls.columnconfigure(0, weight=1)

        self._add_slider(
            controls,
            row=0,
            title="Показатель среды n",
            variable=self.medium_n,
            minimum=self.config.medium_n_min,
            maximum=self.config.medium_n_max,
            formatter=lambda value: f"{value:.3f}",
        )
        self._add_slider(
            controls,
            row=1,
            title="Диаметр луча, мкм",
            variable=self.beam_diameter,
            minimum=self.config.beam_diameter_min_um,
            maximum=self.config.beam_diameter_max_um,
            formatter=lambda value: f"{value:.1f}",
        )
        self._add_slider(
            controls,
            row=2,
            title="Мощность лазера, мВт",
            variable=self.laser_power,
            minimum=self.config.laser_power_min_mw,
            maximum=self.config.laser_power_max_mw,
            formatter=lambda value: f"{value:.0f}",
        )
        self._add_slider(
            controls,
            row=3,
            title="Вязкость, отн. ед.",
            variable=self.viscosity,
            minimum=self.config.viscosity_min,
            maximum=self.config.viscosity_max,
            formatter=lambda value: f"{value:.2f}",
        )

        toggles = ttk.Frame(panel, style="Panel.TFrame")
        toggles.grid(row=3, column=0, sticky="ew", pady=(12, 8))
        toggles.columnconfigure(0, weight=1)
        ttk.Checkbutton(
            toggles,
            text="Brownian motion",
            variable=self.brownian_enabled,
        ).grid(row=0, column=0, sticky="w", pady=2)
        ttk.Checkbutton(
            toggles,
            text="Векторы сил",
            variable=self.force_arrows_enabled,
        ).grid(row=1, column=0, sticky="w", pady=2)
        ttk.Checkbutton(
            toggles,
            text="Подписи частиц",
            variable=self.labels_enabled,
        ).grid(row=2, column=0, sticky="w", pady=2)

        buttons = ttk.Frame(panel, style="Panel.TFrame")
        buttons.grid(row=4, column=0, sticky="ew", pady=(8, 14))
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        ttk.Button(buttons, textvariable=self.pause_button_text, command=self._toggle_pause).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ttk.Button(buttons, text="Сброс", command=self._reset_world).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )

        readout_box = ttk.Frame(panel, style="Panel.TFrame", padding=(0, 12, 0, 0))
        readout_box.grid(row=5, column=0, sticky="ew")
        ttk.Label(readout_box, text="Измерения под лучом", style="Metric.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            readout_box,
            textvariable=self.readout_text,
            style="Body.TLabel",
            wraplength=self.config.sidebar_width - 34,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        legend = ttk.Frame(panel, style="Panel.TFrame", padding=(0, 16, 0, 0))
        legend.grid(row=6, column=0, sticky="ew")
        ttk.Label(legend, text="Объекты", style="Metric.TLabel").grid(row=0, column=0, sticky="w")
        rows = (
            ("эритроцит", "n≈1.397, цель игры", "#d94b50"),
            ("тромбоцит", "n≈1.370", "#c58bd6"),
            ("лейкоцит", "n≈1.365", "#d9eef5"),
            ("липидная капля", "n≈1.462", "#f0cf63"),
            ("везикула", "n≈1.342", "#74c9c6"),
        )
        for index, (name, note, color) in enumerate(rows, start=1):
            item = ttk.Frame(legend, style="Panel.TFrame")
            item.grid(row=index, column=0, sticky="ew", pady=3)
            swatch = tk.Canvas(item, width=16, height=16, highlightthickness=0, background="#f5f7f8")
            swatch.grid(row=0, column=0, sticky="w", padx=(0, 7))
            swatch.create_oval(2, 2, 14, 14, fill=color, outline="#526b70")
            ttk.Label(
                item,
                text=f"{name}: {note}",
                style="Body.TLabel",
                wraplength=self.config.sidebar_width - 68,
            ).grid(row=0, column=1, sticky="w")

    def _add_slider(
        self,
        parent: ttk.Frame,
        row: int,
        title: str,
        variable: tk.DoubleVar,
        minimum: float,
        maximum: float,
        formatter,
    ) -> None:
        container = ttk.Frame(parent, style="Panel.TFrame")
        container.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        container.columnconfigure(0, weight=1)
        value_var = tk.StringVar(value=formatter(variable.get()))

        def update_value(_value: str) -> None:
            value_var.set(formatter(variable.get()))

        label_row = ttk.Frame(container, style="Panel.TFrame")
        label_row.grid(row=0, column=0, sticky="ew")
        label_row.columnconfigure(0, weight=1)
        ttk.Label(label_row, text=title, style="Body.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(label_row, textvariable=value_var, style="Metric.TLabel").grid(
            row=0, column=1, sticky="e"
        )
        ttk.Scale(
            container,
            from_=minimum,
            to=maximum,
            variable=variable,
            orient="horizontal",
            command=update_value,
        ).grid(row=1, column=0, sticky="ew", pady=(4, 0))

    def _bind_events(self) -> None:
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Enter>", self._on_mouse_move)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.canvas.bind("<Button-1>", self._on_mouse_move)
        self.root.bind("<space>", lambda _event: self._toggle_pause())
        self.root.bind("<r>", lambda _event: self._reset_world())
        self.root.bind("<R>", lambda _event: self._reset_world())

    def _on_mouse_move(self, event: tk.Event) -> None:
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        x = min(max(event.x, 0), width)
        y = min(max(event.y, 0), height)
        self.laser_position_um = self._screen_to_world(x, y)

    def _on_mouse_leave(self, _event: tk.Event) -> None:
        self.laser_position_um = None

    def _toggle_pause(self) -> None:
        self.paused = not self.paused
        self.pause_button_text.set("Продолжить" if self.paused else "Пауза")

    def _reset_world(self) -> None:
        self.world.reset()
        self.last_frame_time = time.perf_counter()

    def _controls(self) -> ControlState:
        return ControlState(
            n_medium=float(self.medium_n.get()),
            beam_diameter_um=float(self.beam_diameter.get()),
            laser_power_mw=float(self.laser_power.get()),
            viscosity=float(self.viscosity.get()),
            brownian_enabled=bool(self.brownian_enabled.get()),
        )

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = now - self.last_frame_time
        self.last_frame_time = now

        controls = self._controls()
        if not self.paused:
            self.world.step(dt, controls, self.laser_position_um)
        self._draw(controls)
        self.root.after(self.config.update_ms, self._tick)

    def _screen_to_world(self, x: float, y: float) -> tuple[float, float]:
        return (
            x / max(1, self.canvas.winfo_width()) * self.config.world_width_um,
            y / max(1, self.canvas.winfo_height()) * self.config.world_height_um,
        )

    def _world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        return (
            x / self.config.world_width_um * max(1, self.canvas.winfo_width()),
            y / self.config.world_height_um * max(1, self.canvas.winfo_height()),
        )

    def _um_to_screen(self, value_um: float) -> float:
        scale_x = max(1, self.canvas.winfo_width()) / self.config.world_width_um
        scale_y = max(1, self.canvas.winfo_height()) / self.config.world_height_um
        return value_um * 0.5 * (scale_x + scale_y)

    def _draw(self, controls: ControlState) -> None:
        self.canvas.delete("all")
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        self._draw_background(width, height)

        if self.laser_position_um is not None:
            self._draw_laser(controls)

        if self.force_arrows_enabled.get():
            self._draw_force_arrows()

        for particle in self.world.particles:
            self._draw_particle(particle)

        if self.laser_position_um is not None:
            self._draw_laser_cursor(controls)

        self._update_text(controls)

    def _draw_background(self, width: int, height: int) -> None:
        bands = 28
        top = (223, 246, 243)
        bottom = (239, 247, 244)
        for index in range(bands):
            t = index / max(1, bands - 1)
            red = round(top[0] * (1.0 - t) + bottom[0] * t)
            green = round(top[1] * (1.0 - t) + bottom[1] * t)
            blue = round(top[2] * (1.0 - t) + bottom[2] * t)
            y0 = index * height / bands
            y1 = (index + 1) * height / bands + 1
            self.canvas.create_rectangle(
                0,
                y0,
                width,
                y1,
                fill=f"#{red:02x}{green:02x}{blue:02x}",
                outline="",
            )

        rail_color = "#8fbfc0"
        self.canvas.create_rectangle(0, 0, width, 8, fill=rail_color, outline="")
        self.canvas.create_rectangle(0, height - 8, width, height, fill=rail_color, outline="")
        self.canvas.create_line(0, 8, width, 8, fill="#6ca6a8", width=1)
        self.canvas.create_line(0, height - 8, width, height - 8, fill="#6ca6a8", width=1)

        for x_frac, y_frac, radius, color in self._background_particles:
            x = x_frac * width
            y = y_frac * height
            r = radius * min(width, height)
            self.canvas.create_oval(
                x - r,
                y - r,
                x + r,
                y + r,
                fill=color,
                outline="",
            )

    def _make_background_particles(self) -> tuple[tuple[float, float, float, str], ...]:
        rng = self.world.rng
        colors = ("#cdebe8", "#f6d5d9", "#d8f0ed", "#f8e6dd")
        particles = []
        for _ in range(75):
            particles.append(
                (
                    rng.random(),
                    rng.random(),
                    rng.uniform(0.002, 0.006),
                    rng.choice(colors),
                )
            )
        return tuple(particles)

    def _draw_laser(self, controls: ControlState) -> None:
        assert self.laser_position_um is not None
        x, y = self._world_to_screen(*self.laser_position_um)
        radius = max(5.0, self._um_to_screen(controls.beam_diameter_um) * 0.5)
        power_t = min(1.0, max(0.0, controls.laser_power_mw / self.config.laser_power_max_mw))
        rings = (
            (1.18, "#fff7c7"),
            (0.94, "#ffef9a"),
            (0.72, "#ffe06a"),
            (0.52, "#ffc846"),
            (0.34, "#ffab31"),
            (0.18, "#fff3d6"),
        )
        for scale, color in rings:
            r = radius * scale * (0.72 + 0.28 * power_t)
            self.canvas.create_oval(
                x - r,
                y - r,
                x + r,
                y + r,
                fill=color,
                outline="",
            )
        self.canvas.create_oval(
            x - radius,
            y - radius,
            x + radius,
            y + radius,
            outline="#d28b00",
            width=2,
            dash=(5, 5),
        )

    def _draw_laser_cursor(self, controls: ControlState) -> None:
        assert self.laser_position_um is not None
        x, y = self._world_to_screen(*self.laser_position_um)
        core = max(3.0, self._um_to_screen(controls.beam_diameter_um) * 0.065)
        self.canvas.create_oval(
            x - core,
            y - core,
            x + core,
            y + core,
            fill="#ffffff",
            outline="#a45a00",
            width=1,
        )
        self.canvas.create_line(x - 14, y, x - 5, y, fill="#8d5300", width=1)
        self.canvas.create_line(x + 5, y, x + 14, y, fill="#8d5300", width=1)
        self.canvas.create_line(x, y - 14, x, y - 5, fill="#8d5300", width=1)
        self.canvas.create_line(x, y + 5, x, y + 14, fill="#8d5300", width=1)

    def _draw_force_arrows(self) -> None:
        for particle in self.world.particles:
            force = self.world.force_by_uid.get(particle.uid)
            if force is None or force.intensity < 0.018 or force.magnitude < 0.02:
                continue
            x, y = self._world_to_screen(particle.x, particle.y)
            scale = 0.12 * self._um_to_screen(1.0)
            end_x = x + max(-44.0, min(44.0, force.total_x * scale))
            end_y = y + max(-44.0, min(44.0, force.total_y * scale))
            self.canvas.create_line(
                x,
                y,
                end_x,
                end_y,
                fill="#0a705d",
                width=2,
                arrow=tk.LAST,
                arrowshape=(9, 10, 4),
            )

    def _draw_particle(self, particle: Particle) -> None:
        x, y = self._world_to_screen(particle.x, particle.y)
        r = self._um_to_screen(particle.radius_um)
        if particle.kind.code == "rbc":
            self._draw_red_blood_cell(particle, x, y, r)
        elif particle.kind.code == "platelet":
            self._draw_platelet(particle, x, y, r)
        elif particle.kind.code == "white_cell":
            self._draw_white_cell(particle, x, y, r)
        else:
            self._draw_round_body(particle, x, y, r)

        if particle.captured:
            ring = r + 4.0 + 6.0 * max(0.0, particle.flash_seconds)
            self.canvas.create_oval(
                x - ring,
                y - ring,
                x + ring,
                y + ring,
                outline="#129a79",
                width=2,
            )
        elif particle.capture_seconds > 0.0:
            fraction = min(1.0, particle.capture_seconds / self.config.capture_hold_seconds)
            ring = r + 4.0
            extent = 359.0 * fraction
            self.canvas.create_arc(
                x - ring,
                y - ring,
                x + ring,
                y + ring,
                start=90,
                extent=-extent,
                outline="#147c72",
                width=3,
                style=tk.ARC,
            )

        if self.labels_enabled.get():
            self._draw_particle_label(particle, x, y, r)

    def _draw_red_blood_cell(self, particle: Particle, x: float, y: float, r: float) -> None:
        major = r * 1.18
        minor = r * 0.78
        polygon = self._rotated_ellipse_points(x, y, major, minor, particle.angle, 30)
        self.canvas.create_polygon(
            polygon,
            fill=particle.kind.fill,
            outline=particle.kind.rim,
            width=2,
            smooth=True,
        )
        dimple = self._rotated_ellipse_points(x, y, major * 0.48, minor * 0.34, particle.angle, 24)
        self.canvas.create_polygon(
            dimple,
            fill=particle.kind.core,
            outline="#bd3b42",
            width=1,
            smooth=True,
        )

    def _draw_platelet(self, particle: Particle, x: float, y: float, r: float) -> None:
        points: list[float] = []
        for index in range(9):
            angle = particle.angle + index * 2.0 * math.pi / 9.0
            local_r = r * (0.82 + 0.18 * math.sin(index * 1.7 + particle.uid))
            points.extend([x + math.cos(angle) * local_r, y + math.sin(angle) * local_r])
        self.canvas.create_polygon(
            points,
            fill=particle.kind.fill,
            outline=particle.kind.rim,
            width=1,
            smooth=True,
        )
        self.canvas.create_oval(
            x - r * 0.24,
            y - r * 0.24,
            x + r * 0.24,
            y + r * 0.24,
            fill=particle.kind.core,
            outline="",
        )

    def _draw_white_cell(self, particle: Particle, x: float, y: float, r: float) -> None:
        self.canvas.create_oval(
            x - r,
            y - r,
            x + r,
            y + r,
            fill=particle.kind.fill,
            outline=particle.kind.rim,
            width=2,
        )
        for offset, scale in ((-0.28, 0.42), (0.22, 0.36), (0.02, 0.30)):
            ox = x + math.cos(particle.angle + offset) * r * 0.22
            oy = y + math.sin(particle.angle + offset) * r * 0.20
            self.canvas.create_oval(
                ox - r * scale,
                oy - r * scale * 0.72,
                ox + r * scale,
                oy + r * scale * 0.72,
                fill=particle.kind.core,
                outline="#6e4e9c",
                width=1,
            )

    def _draw_round_body(self, particle: Particle, x: float, y: float, r: float) -> None:
        self.canvas.create_oval(
            x - r,
            y - r,
            x + r,
            y + r,
            fill=particle.kind.fill,
            outline=particle.kind.rim,
            width=2,
        )
        self.canvas.create_oval(
            x - r * 0.48,
            y - r * 0.48,
            x + r * 0.48,
            y + r * 0.48,
            fill=particle.kind.core,
            outline="",
        )
        highlight_x = x - r * 0.34
        highlight_y = y - r * 0.34
        self.canvas.create_oval(
            highlight_x - r * 0.16,
            highlight_y - r * 0.16,
            highlight_x + r * 0.16,
            highlight_y + r * 0.16,
            fill="#ffffff",
            outline="",
        )

    def _draw_particle_label(self, particle: Particle, x: float, y: float, r: float) -> None:
        force = self.world.force_by_uid.get(particle.uid)
        intensity = 0.0 if force is None else force.intensity
        if intensity < 0.08 and not particle.captured:
            return
        text = f"n={particle.kind.refractive_index:.3f}"
        self.canvas.create_text(
            x,
            y - r - 10,
            text=text,
            fill="#26464c",
            font=("Segoe UI", 8, "bold"),
        )

    def _rotated_ellipse_points(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        angle: float,
        count: int,
    ) -> list[float]:
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        points: list[float] = []
        for index in range(count):
            t = index * 2.0 * math.pi / count
            local_x = math.cos(t) * rx
            local_y = math.sin(t) * ry
            points.extend(
                [
                    cx + local_x * cos_a - local_y * sin_a,
                    cy + local_x * sin_a + local_y * cos_a,
                ]
            )
        return points

    def _update_text(self, controls: ControlState) -> None:
        target_count = sum(1 for particle in self.world.particles if particle.kind.is_target)
        self.status_text.set(
            " | ".join(
                (
                    f"Очки: {self.world.score}",
                    f"эритроциты: {self.world.captured_targets}/{target_count}",
                    f"всего захвачено: {self.world.captured_total}",
                    f"время: {self.world.elapsed_seconds:05.1f} c",
                    "Space - пауза, R - сброс",
                )
            )
        )

        nearest, force, distance = self.world.nearest_particle(self.laser_position_um)
        if nearest is None or force is None:
            self.readout_text.set(
                "Наведи мышь на поле: центр курсора станет осью лазера, "
                "а желтый контур покажет диаметр Gaussian beam."
            )
            return

        contrast = contrast_factor(nearest.kind.refractive_index, controls.n_medium)
        self.readout_text.set(
            "\n".join(
                (
                    f"ближайший объект: {nearest.kind.label}",
                    f"расстояние до оси: {distance:.2f} мкм",
                    f"I/I0: {force.intensity:.3f}",
                    f"K контраста: {contrast:+.4f}",
                    f"Fgrad: ({force.gradient_x:+.1f}, {force.gradient_y:+.1f})",
                    f"Frad: ({force.scattering_x:+.1f}, {force.scattering_y:+.1f})",
                    f"Fsum: ({force.total_x:+.1f}, {force.total_y:+.1f})",
                )
            )
        )


def main() -> None:
    app = BloodTweezerGameApp()
    app.run()
