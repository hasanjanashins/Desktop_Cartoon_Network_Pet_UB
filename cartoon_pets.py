#!/usr/bin/env python3
"""Desktop-CartoonPet_CN: Standalone multi-pet desktop runner & control panel.

Runs Doraemon, Shin Chan, Ninja Hattori, Chhota Bheem, Keymon Ache, and
Mighty Raju as transparent, always-on-top, click-through (or interactive)
animated desktop buddies with an independent state/config directory and
a sleek dark-mode control panel UI.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import signal
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from cartoon_vfx import (
    CANVAS_SIZE,
    CHARACTERS,
    SPRITE_SIZE,
    load_gif_frames,
    render_pet_frame,
    resolve_character_name,
)

TICK_MS = 50
POINTER_DODGE_RADIUS = 110.0


def project_root() -> Path:
    return Path(__file__).resolve().parent


def assets_root() -> Path:
    return project_root() / "assets"


def state_dir() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg and os.path.isabs(xdg) else Path.home() / ".local" / "state"
    return base / "cartoon-pets"


def pid_file_path() -> Path:
    return state_dir() / "cartoon-pets.pid"


def _ensure_x11_backend_if_wayland() -> None:
    """Re-exec with GDK_BACKEND=x11 on Wayland+XWayland so overlays stay transparent & click-through."""
    if (
        sys.platform.startswith("linux")
        and os.environ.get("DISPLAY")
        and os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
        and os.environ.get("GDK_BACKEND") != "x11"
        and not os.environ.get("CARTOON_PETS_NO_REEXEC")
    ):
        env = dict(os.environ)
        env["GDK_BACKEND"] = "x11"
        os.execvpe(sys.executable, [sys.executable, *sys.argv], env)


@dataclass
class PetRenderState:
    view: str
    facing_right: bool
    depth_scale: float
    offset_x: float
    offset_y: float
    scale_x: float
    scale_y: float
    tilt_deg: float
    emote: Optional[str]
    emote_progress: float
    frame_speed: float


class CartoonPetBrain:
    """Independent state machine & smooth 2D/3D depth physics for one cartoon buddy."""

    def __init__(
        self,
        name: str,
        x: float,
        y: float,
        bounds: Tuple[float, float, float, float],
        *,
        speed_multiplier: float = 1.0,
        rng: Optional[random.Random] = None,
    ) -> None:
        if name not in CHARACTERS:
            raise ValueError(f"Unknown character: {name!r}")
        self.name = name
        self.power_emote = CHARACTERS[name]["power"]
        self.x = float(x)
        self.y = float(y)
        self.min_x, self.min_y, self.max_x, self.max_y = bounds
        self.speed_multiplier = max(0.25, float(speed_multiplier))
        self.rng = rng or random.Random()

        self.state = "roam"
        self.tick = 0
        self.total_ticks = 60
        self.vx = 0.0
        self.vy = 0.0
        self.facing_right = bool(self.rng.choice((True, False)))
        self.view = "front"
        self.paused = False
        self._pending_dodge: Optional[Tuple[float, float]] = None
        self._dodge_cooldown = 0
        self._pick_next_state(initial=True)

    def set_bounds(self, bounds: Tuple[float, float, float, float]) -> None:
        self.min_x, self.min_y, self.max_x, self.max_y = bounds
        self.x = max(self.min_x, min(self.max_x, self.x))
        self.y = max(self.min_y, min(self.max_y, self.y))

    def depth_scale(self) -> float:
        span = max(1.0, self.max_y - self.min_y)
        frac = max(0.0, min(1.0, (self.y - self.min_y) / span))
        return 0.78 + frac * 0.34

    def _pick_velocity(self, speed: float) -> Tuple[float, float]:
        ang = self.rng.uniform(0.0, math.tau)
        vx = math.cos(ang) * speed
        vy = math.sin(ang) * speed * 0.65
        if abs(vx) < 0.8:
            vx = 1.4 if self.facing_right else -1.4
        return vx, vy

    def _pick_next_state(self, *, initial: bool = False) -> None:
        self.tick = 0
        if initial:
            choice = "roam"
        else:
            choice = self.rng.choices(
                ("roam", "dash", "hop", "look", "nap", "power"),
                weights=(3.4, 2.0, 1.8, 1.5, 0.8, 1.4),
                k=1,
            )[0]

        self.state = choice
        if choice == "roam":
            self.total_ticks = self.rng.randint(45, 95)
            self.vx, self.vy = self._pick_velocity(self.rng.uniform(2.2, 3.6))
        elif choice == "dash":
            self.total_ticks = self.rng.randint(24, 42)
            self.vx, self.vy = self._pick_velocity(self.rng.uniform(4.8, 6.6))
        elif choice == "hop":
            self.total_ticks = self.rng.randint(24, 38)
            self.vx, self.vy = 0.0, 0.0
        elif choice == "look":
            self.total_ticks = self.rng.randint(26, 44)
            self.vx, self.vy = 0.0, 0.0
        elif choice == "nap":
            self.total_ticks = self.rng.randint(44, 72)
            self.vx, self.vy = 0.0, 0.0
        elif choice == "power":
            self.total_ticks = 28
            self.vx, self.vy = 0.0, 0.0

        if abs(self.vx) > 0.1:
            self.facing_right = self.vx > 0

    def trigger_power(self) -> None:
        """Immediately perform this character's signature cartoon power move."""
        self.state = "power"
        self.tick = 0
        self.total_ticks = 28
        self.vx = 0.0
        self.vy = 0.0

    def check_pointer_proximity(self, px: float, py: float, canvas_size: int = CANVAS_SIZE) -> bool:
        """Trigger signature power + dodge when cursor gets close."""
        if self.paused or self._dodge_cooldown > 0 or self.state in ("power", "dodge"):
            return False
        cx = self.x + canvas_size * 0.5
        cy = self.y + canvas_size * 0.5
        dx = cx - px
        dy = cy - py
        dist = math.hypot(dx, dy)
        if dist >= POINTER_DODGE_RADIUS:
            return False
        if dist < 1e-3:
            dx, dy, dist = 1.0, 0.0, 1.0
        ux, uy = dx / dist, dy / dist
        self._pending_dodge = (ux * 6.2, uy * 4.8)
        self.facing_right = ux >= 0
        self.trigger_power()
        self._dodge_cooldown = 40
        return True

    def step(self) -> PetRenderState:
        if self._dodge_cooldown > 0:
            self._dodge_cooldown -= 1

        if self.paused:
            return PetRenderState(
                view="front",
                facing_right=self.facing_right,
                depth_scale=self.depth_scale(),
                offset_x=0.0,
                offset_y=0.0,
                scale_x=1.0,
                scale_y=1.0,
                tilt_deg=0.0,
                emote=None,
                emote_progress=0.0,
                frame_speed=0.6,
            )

        t = self.tick / max(1, self.total_ticks)
        offset_x = 0.0
        offset_y = 0.0
        scale_x = 1.0
        scale_y = 1.0
        tilt_deg = 0.0
        emote: Optional[str] = None
        emote_progress = 0.0
        frame_speed = 1.0

        if self.state in ("roam", "dash", "dodge"):
            nx = self.x + self.vx * self.speed_multiplier
            ny = self.y + self.vy * self.speed_multiplier
            if nx <= self.min_x or nx >= self.max_x:
                self.vx = -self.vx
                nx = max(self.min_x, min(self.max_x, nx))
            if ny <= self.min_y or ny >= self.max_y:
                self.vy = -self.vy
                ny = max(self.min_y, min(self.max_y, ny))
            self.x, self.y = nx, ny
            if abs(self.vx) > 0.15:
                self.facing_right = self.vx > 0
            self.view = "back" if self.vy < -0.4 else "front"

            stride = 0.42 if self.state == "roam" else 0.72
            bounce = abs(math.sin(self.tick * stride))
            offset_y = -bounce * (4.5 if self.state == "roam" else 7.0)
            tilt_deg = math.sin(self.tick * stride) * (4.0 if self.state == "roam" else 7.5)
            frame_speed = 1.2 if self.state == "roam" else 1.7
            if self.state in ("dash", "dodge") and self.tick % 6 < 3:
                emote = "dust"
                emote_progress = (self.tick % 6) / 5.0

        elif self.state == "hop":
            self.view = "front"
            hop = abs(math.sin(t * math.pi * 3.0))
            offset_y = -hop * 14.0
            scale_x = 1.0 + (0.25 - hop) * 0.14
            scale_y = 1.0 - (0.25 - hop) * 0.14
            emote = "sparkle"
            emote_progress = t
            frame_speed = 1.3

        elif self.state == "look":
            self.view = "front"
            if self.tick in (10, 24):
                self.facing_right = not self.facing_right
            offset_y = -abs(math.sin(self.tick * 0.22)) * 2.5
            tilt_deg = math.sin(self.tick * 0.2) * 3.5

        elif self.state == "nap":
            self.view = "front"
            breath = math.sin(self.tick * 0.16)
            scale_x = 1.0 + breath * 0.05
            scale_y = 1.0 - breath * 0.04
            emote = "zzz"
            emote_progress = (self.tick % 24) / 23.0
            frame_speed = 0.4

        elif self.state == "power":
            self.view = "front"
            emote = self.power_emote
            emote_progress = t
            sign = 1.0 if self.facing_right else -1.0
            if emote == "bamboo_copter":
                offset_y = -math.sin(t * math.pi) * 14.0
                tilt_deg = math.sin(self.tick * 0.35) * 6.0
            elif emote == "chocobi_party":
                wiggle = math.sin(self.tick * 0.6)
                offset_x = wiggle * 4.5
                offset_y = -abs(wiggle) * 4.5
                tilt_deg = wiggle * 11.0
            elif emote in ("shuriken_storm", "mighty_punch"):
                lunge = math.sin(min(1.0, t * 1.8) * math.pi)
                offset_x = sign * lunge * 8.0
                offset_y = -lunge * 5.5
                tilt_deg = sign * lunge * 10.0
            elif emote in ("laddoo_boost", "toyland_sparkles"):
                hop = abs(math.sin(t * math.pi * 2.0))
                offset_y = -hop * 9.0
                scale_x = 1.0 + hop * 0.08
                scale_y = 1.0 - hop * 0.05
            frame_speed = 1.6

        render_state = PetRenderState(
            view=self.view,
            facing_right=self.facing_right,
            depth_scale=self.depth_scale(),
            offset_x=offset_x,
            offset_y=offset_y,
            scale_x=scale_x,
            scale_y=scale_y,
            tilt_deg=tilt_deg,
            emote=emote,
            emote_progress=emote_progress,
            frame_speed=frame_speed,
        )

        self.tick += 1
        if self.tick >= self.total_ticks:
            if self.state == "power" and self._pending_dodge is not None:
                self.vx, self.vy = self._pending_dodge
                self._pending_dodge = None
                self.state = "dodge"
                self.tick = 0
                self.total_ticks = 26
                if abs(self.vx) > 0.1:
                    self.facing_right = self.vx > 0
            else:
                self._pick_next_state()

        return render_state


def stop_running_instances() -> int:
    """Terminate any running cartoon_pets.py instance tracked by its PID file."""
    pfile = pid_file_path()
    if not pfile.is_file():
        return 0
    try:
        pid = int(pfile.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pfile.unlink(missing_ok=True)
        return 0
    stopped = 0
    if pid != os.getpid():
        try:
            os.kill(pid, signal.SIGTERM)
            stopped = 1
        except OSError:
            pass
    pfile.unlink(missing_ok=True)
    return stopped


def write_pid_file() -> None:
    state_dir().mkdir(parents=True, exist_ok=True)
    pid_file_path().write_text(f"{os.getpid()}\n", encoding="utf-8")


def remove_pid_file() -> None:
    pfile = pid_file_path()
    try:
        if pfile.is_file() and pfile.read_text(encoding="utf-8").strip() == str(os.getpid()):
            pfile.unlink()
    except OSError:
        pass


# ---------------------------------------------------------------------------
# GTK3 Transparent Overlay & Control Panel Application
# ---------------------------------------------------------------------------


class CartoonPetsApp:
    """Manages floating transparent pet overlays and the optional dark control panel."""

    def __init__(
        self,
        initial_pets: Sequence[str],
        *,
        show_panel: bool = True,
        interactive: bool = False,
        speed: float = 1.0,
    ) -> None:
        import cairo
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

        self.Gtk = Gtk
        self.Gdk = Gdk
        self.GdkPixbuf = GdkPixbuf
        self.GLib = GLib
        self.cairo = cairo

        self.interactive = interactive
        self.speed = max(0.25, min(2.5, float(speed)))
        self.active_pets: Dict[str, dict] = {}
        self.panel_switches: Dict[str, object] = {}
        self.panel_window = None
        self._syncing_switch = False

        self.bounds = self._detect_bounds()
        self.sprites = self._preload_sprites()
        self._pointer_tracker = None
        try:
            from x11_overlay import PointerTracker
            self._pointer_tracker = PointerTracker()
        except Exception:
            self._pointer_tracker = None

        self._install_pet_css()

        write_pid_file()
        signal.signal(signal.SIGTERM, lambda *_: self.quit())
        signal.signal(signal.SIGINT, lambda *_: self.quit())

        if show_panel:
            self._build_control_panel()

        for name in initial_pets:
            self.summon(name)

        self.GLib.timeout_add(TICK_MS, self._on_tick)

    def _install_pet_css(self) -> None:
        css = self.Gtk.CssProvider()
        css.load_from_data(b"""
            #cartoon-pet-window, #cartoon-pet-window * {
                background-color: transparent;
                background-image: none;
                border: none;
                box-shadow: none;
                outline: none;
                margin: 0;
                padding: 0;
            }
        """)
        screen = self.Gdk.Screen.get_default()
        if screen is not None:
            self.Gtk.StyleContext.add_provider_for_screen(
                screen, css, self.Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def _detect_bounds(self) -> Tuple[float, float, float, float]:
        disp = self.Gdk.Display.get_default()
        if disp is not None:
            mon = disp.get_primary_monitor() or (disp.get_monitor(0) if disp.get_n_monitors() > 0 else None)
            if mon is not None:
                geo = mon.get_geometry()
                return (
                    float(geo.x),
                    float(geo.y),
                    float(geo.x + max(100, geo.width - CANVAS_SIZE)),
                    float(geo.y + max(100, geo.height - CANVAS_SIZE)),
                )
        return (0.0, 0.0, 1200.0, 720.0)

    def _preload_sprites(self) -> Dict[str, Dict[str, List[Tuple[object, int]]]]:
        adir = assets_root()
        loaded: Dict[str, Dict[str, List[Tuple[object, int]]]] = {}
        for name, meta in CHARACTERS.items():
            loaded[name] = {
                "front": load_gif_frames(adir / meta["front"]),
                "back": load_gif_frames(adir / meta["back"]),
            }
        return loaded

    def _pil_to_pixbuf(self, img) -> object:
        w, h = img.size
        return self.GdkPixbuf.Pixbuf.new_from_bytes(
            self.GLib.Bytes.new(img.tobytes("raw", "RGBA")),
            self.GdkPixbuf.Colorspace.RGB,
            True,
            8,
            w,
            h,
            w * 4,
        )

    def _apply_window_mode(self, win, title: Optional[str] = None) -> None:
        gdk_win = win.get_window()
        if gdk_win is None:
            return
        if hasattr(gdk_win, "set_shadow_width"):
            try:
                gdk_win.set_shadow_width(0, 0, 0, 0)
            except Exception:
                pass
        if self.interactive:
            win.set_accept_focus(True)
            try:
                gdk_win.input_shape_combine_region(None, 0, 0)
            except Exception:
                pass
        else:
            win.set_accept_focus(False)
            try:
                gdk_win.input_shape_combine_region(self.cairo.Region(), 0, 0)
            except Exception:
                pass
        win.set_keep_above(True)
        win_title = title or win.get_title()
        if win_title:
            try:
                from x11_overlay import apply_overlay_hints
                apply_overlay_hints(
                    win_title,
                    click_through=not self.interactive,
                    restore_input_shape=self.interactive,
                    no_focus=not self.interactive,
                    always_on_top=True,
                    skip_taskbar=True,
                    sticky=True,
                )
            except Exception:
                pass

    def summon(self, name: str) -> None:
        if name in self.active_pets or name not in CHARACTERS:
            return

        Gtk = self.Gtk
        Gdk = self.Gdk

        title = f"CartoonPet-{name}"
        win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        win.set_title(title)
        win.set_name("cartoon-pet-window")
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_default_size(CANVAS_SIZE, CANVAS_SIZE)
        win.set_size_request(CANVAS_SIZE, CANVAS_SIZE)
        win.set_keep_above(True)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.stick()
        win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        win.set_accept_focus(self.interactive)
        win.set_focus_on_map(False)

        screen = win.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            win.set_visual(visual)

        min_x, min_y, max_x, max_y = self.bounds
        sx = random.uniform(min_x + 40, max(min_x + 60, max_x - 40))
        sy = random.uniform(min_y + 40, max(min_y + 60, max_y - 40))
        brain = CartoonPetBrain(name, sx, sy, self.bounds, speed_multiplier=self.speed)

        initial_pose = brain.step()
        initial_frame = self.sprites[name][initial_pose.view][0][0]
        initial_comp = render_pet_frame(
            initial_frame,
            facing_right=initial_pose.facing_right,
            view=initial_pose.view,
            depth_scale=initial_pose.depth_scale,
            offset_x=initial_pose.offset_x,
            offset_y=initial_pose.offset_y,
            scale_x=initial_pose.scale_x,
            scale_y=initial_pose.scale_y,
            tilt_deg=initial_pose.tilt_deg,
            emote=initial_pose.emote,
            emote_progress=initial_pose.emote_progress,
            canvas_size=CANVAS_SIZE,
            sprite_size=SPRITE_SIZE,
        )
        image = Gtk.Image.new_from_pixbuf(self._pil_to_pixbuf(initial_comp))
        win.add(image)

        pet_rec = {
            "window": win,
            "image": image,
            "brain": brain,
            "frame_idx": 0,
            "elapsed_ms": 0.0,
            "drag": None,
        }

        win.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        win.connect("button-press-event", lambda w, ev, n=name: self._on_pet_click(n, ev))
        win.connect("button-release-event", lambda w, ev, n=name: self._on_pet_release(n))
        win.connect("motion-notify-event", lambda w, ev, n=name: self._on_pet_drag(n, ev))
        win.connect("realize", lambda w, t=title: self._apply_window_mode(w, t))
        win.connect("map-event", lambda w, _ev, t=title: (self._apply_window_mode(w, t), False)[1])

        win.move(int(round(brain.x)), int(round(brain.y)))
        win.show_all()
        self._apply_window_mode(win, title)
        self.GLib.idle_add(lambda w=win, t=title: (self._apply_window_mode(w, t), False)[1])

        self.active_pets[name] = pet_rec
        self._sync_panel_switch(name, True)

    def dismiss(self, name: str) -> None:
        rec = self.active_pets.pop(name, None)
        if rec is not None:
            rec["window"].destroy()
        self._sync_panel_switch(name, False)
        if not self.active_pets and self.panel_window is None:
            self.quit()

    def _sync_panel_switch(self, name: str, active: bool) -> None:
        sw = self.panel_switches.get(name)
        if sw is not None and sw.get_active() != active:
            self._syncing_switch = True
            try:
                sw.set_active(active)
            finally:
                self._syncing_switch = False

    def _on_pet_click(self, name: str, ev) -> bool:
        if not self.interactive or name not in self.active_pets:
            return False
        rec = self.active_pets[name]
        if ev.button == 3:
            self.dismiss(name)
            return True
        if ev.button == 1:
            if getattr(ev, "type", None) == self.Gdk.EventType._2BUTTON_PRESS:
                rec["brain"].trigger_power()
                return True
            rec["brain"].paused = True
            rec["drag"] = (ev.x_root - rec["brain"].x, ev.y_root - rec["brain"].y)
            return True
        return False

    def _on_pet_drag(self, name: str, ev) -> bool:
        rec = self.active_pets.get(name)
        if rec is None or rec["drag"] is None:
            return False
        ox, oy = rec["drag"]
        brain = rec["brain"]
        brain.x = max(brain.min_x, min(brain.max_x, ev.x_root - ox))
        brain.y = max(brain.min_y, min(brain.max_y, ev.y_root - oy))
        rec["window"].move(int(round(brain.x)), int(round(brain.y)))
        return True

    def _on_pet_release(self, name: str) -> bool:
        rec = self.active_pets.get(name)
        if rec is not None:
            rec["drag"] = None
            rec["brain"].paused = False
        return False

    def _global_pointer(self) -> Optional[Tuple[float, float]]:
        if self._pointer_tracker is not None:
            pos = self._pointer_tracker.get_position()
            if pos is not None:
                rx, ry = pos
                disp = self.Gdk.Display.get_default()
                if hasattr(self._pointer_tracker, "get_screen_size") and disp is not None:
                    x11_sz = self._pointer_tracker.get_screen_size()
                    mon = disp.get_primary_monitor() or (
                        disp.get_monitor(0) if disp.get_n_monitors() > 0 else None
                    )
                    if x11_sz and x11_sz[0] > 0 and x11_sz[1] > 0 and mon is not None:
                        geo = mon.get_geometry()
                        if geo.width > 0 and geo.height > 0:
                            return rx * (geo.width / x11_sz[0]), ry * (geo.height / x11_sz[1])
                return float(rx), float(ry)
        disp = self.Gdk.Display.get_default()
        if disp is None:
            return None
        seat = disp.get_default_seat()
        if seat is None:
            return None
        ptr = seat.get_pointer()
        if ptr is None:
            return None
        _, x, y = ptr.get_position()
        return float(x), float(y)

    def _on_tick(self) -> bool:
        ptr = self._global_pointer()
        for name, rec in list(self.active_pets.items()):
            brain: CartoonPetBrain = rec["brain"]
            if ptr is not None and not self.interactive:
                brain.check_pointer_proximity(ptr[0], ptr[1], canvas_size=CANVAS_SIZE)

            pose = brain.step()
            frames = self.sprites[name][pose.view]
            rec["elapsed_ms"] += TICK_MS * pose.frame_speed
            while rec["elapsed_ms"] >= frames[rec["frame_idx"] % len(frames)][1]:
                rec["elapsed_ms"] -= frames[rec["frame_idx"] % len(frames)][1]
                rec["frame_idx"] = (rec["frame_idx"] + 1) % len(frames)

            base_img = frames[rec["frame_idx"] % len(frames)][0]
            comp = render_pet_frame(
                base_img,
                facing_right=pose.facing_right,
                view=pose.view,
                depth_scale=pose.depth_scale,
                offset_x=pose.offset_x,
                offset_y=pose.offset_y,
                scale_x=pose.scale_x,
                scale_y=pose.scale_y,
                tilt_deg=pose.tilt_deg,
                emote=pose.emote,
                emote_progress=pose.emote_progress,
                canvas_size=CANVAS_SIZE,
                sprite_size=SPRITE_SIZE,
            )
            rec["image"].set_from_pixbuf(self._pil_to_pixbuf(comp))
            rec["window"].move(int(round(brain.x)), int(round(brain.y)))
        return True

    def _build_control_panel(self) -> None:
        Gtk = self.Gtk
        win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        win.set_title("Desktop Cartoon Pets")
        win.set_default_size(430, 520)
        win.set_resizable(False)
        win.connect("destroy", lambda *_: self.quit())

        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window#cartoon-panel { background-color: #181B24; color: #F1F5F9; }
            .title-label { font-size: 18px; font-weight: bold; color: #F8FAFC; }
            .subtitle-label { font-size: 11px; color: #94A3B8; }
            .pet-card { background-color: #232836; border-radius: 10px; padding: 8px 12px; }
            .pet-name { font-size: 14px; font-weight: bold; color: #F8FAFC; }
            .pet-sub { font-size: 11px; color: #94A3B8; }
            button.power-btn { background: #334155; color: #F8FAFC; border-radius: 6px; padding: 4px 10px; }
            button.action-btn { background: #2563EB; color: #FFFFFF; border-radius: 6px; padding: 6px 12px; font-weight: bold; }
            button.danger-btn { background: #DC2626; color: #FFFFFF; border-radius: 6px; padding: 6px 12px; font-weight: bold; }
        """)
        Gtk.StyleContext.add_provider_for_screen(
            win.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        win.set_name("cartoon-panel")

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_border_width(14)
        win.add(outer)

        header = Gtk.Label(label="Desktop Cartoon Pets")
        header.get_style_context().add_class("title-label")
        header.set_xalign(0.0)
        outer.pack_start(header, False, False, 0)

        sub = Gtk.Label(label="Summon your cartoon buddies onto the desktop & trigger powers")
        sub.get_style_context().add_class("subtitle-label")
        sub.set_xalign(0.0)
        outer.pack_start(sub, False, False, 0)

        for name, meta in CHARACTERS.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.get_style_context().add_class("pet-card")

            thumb = self.sprites[name]["front"][0][0].resize((40, 44))
            img = Gtk.Image.new_from_pixbuf(self._pil_to_pixbuf(thumb))
            row.pack_start(img, False, False, 0)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            lbl = Gtk.Label(label=meta["display_name"])
            lbl.get_style_context().add_class("pet-name")
            lbl.set_xalign(0.0)
            power_lbl = Gtk.Label(label=f"Power: {meta['power_label']}")
            power_lbl.get_style_context().add_class("pet-sub")
            power_lbl.set_xalign(0.0)
            info.pack_start(lbl, False, False, 0)
            info.pack_start(power_lbl, False, False, 0)
            row.pack_start(info, True, True, 0)

            pbtn = Gtk.Button(label="⚡ Power")
            pbtn.get_style_context().add_class("power-btn")
            pbtn.connect("clicked", lambda _b, n=name: self._trigger_or_summon(n))
            row.pack_start(pbtn, False, False, 0)

            sw = Gtk.Switch()
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("notify::active", self._on_switch_toggled, name)
            self.panel_switches[name] = sw
            row.pack_start(sw, False, False, 0)

            outer.pack_start(row, False, False, 0)

        # Controls bar
        ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        speed_lbl = Gtk.Label(label="Speed:")
        ctrl.pack_start(speed_lbl, False, False, 0)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.5, 2.0, 0.25)
        scale.set_value(self.speed)
        scale.set_draw_value(True)
        scale.connect("value-changed", self._on_speed_change)
        ctrl.pack_start(scale, True, True, 0)

        drag_chk = Gtk.CheckButton(label="Interactive Drag")
        drag_chk.set_active(self.interactive)
        drag_chk.connect("toggled", self._on_interactive_toggle)
        ctrl.pack_start(drag_chk, False, False, 0)
        outer.pack_start(ctrl, False, False, 0)

        # Footer buttons
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        all_btn = Gtk.Button(label="Summon All 6")
        all_btn.get_style_context().add_class("action-btn")
        all_btn.connect("clicked", lambda *_: [self.summon(n) for n in CHARACTERS])
        actions.pack_start(all_btn, True, True, 0)

        none_btn = Gtk.Button(label="Dismiss All")
        none_btn.get_style_context().add_class("power-btn")
        none_btn.connect("clicked", lambda *_: [self.dismiss(n) for n in list(self.active_pets)])
        actions.pack_start(none_btn, True, True, 0)

        quit_btn = Gtk.Button(label="Quit")
        quit_btn.get_style_context().add_class("danger-btn")
        quit_btn.connect("clicked", lambda *_: self.quit())
        actions.pack_start(quit_btn, False, False, 0)
        outer.pack_start(actions, False, False, 0)

        win.show_all()
        self.panel_window = win

    def _on_switch_toggled(self, sw, _pspec, name: str) -> None:
        if self._syncing_switch:
            return
        if sw.get_active():
            self.summon(name)
        else:
            self.dismiss(name)

    def _trigger_or_summon(self, name: str) -> None:
        if name not in self.active_pets:
            self.summon(name)
        self.active_pets[name]["brain"].trigger_power()

    def _on_speed_change(self, scale) -> None:
        self.speed = float(scale.get_value())
        for rec in self.active_pets.values():
            rec["brain"].speed_multiplier = self.speed

    def _on_interactive_toggle(self, btn) -> None:
        self.interactive = bool(btn.get_active())
        for rec in self.active_pets.values():
            self._apply_window_mode(rec["window"])

    def run(self) -> None:
        self.Gtk.main()

    def quit(self) -> None:
        for rec in list(self.active_pets.values()):
            rec["window"].destroy()
        self.active_pets.clear()
        remove_pid_file()
        self.Gtk.main_quit()


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="cartoon_pets.py",
        description="Launch Doraemon, Shin Chan, Ninja Hattori, Chhota Bheem, Keymon Ache & Mighty Raju on your desktop.",
    )
    parser.add_argument(
        "characters",
        nargs="*",
        help="Characters to summon (e.g. doraemon shinchan). Defaults to doraemon when no flags are given.",
    )
    parser.add_argument("--all", action="store_true", help="Summon all 6 cartoon buddies")
    parser.add_argument("--no-panel", action="store_true", help="Hide the control panel window (floating sprites only)")
    parser.add_argument("--interactive", action="store_true", help="Allow dragging, double-click power, and right-click dismiss")
    parser.add_argument("--speed", type=float, default=1.0, help="Movement speed multiplier (default: 1.0)")
    parser.add_argument("--detach", action="store_true", help="Run detached in background session")
    parser.add_argument("--foreground", action="store_true", help="Keep attached to terminal (overrides auto-detach for short commands)")
    parser.add_argument("--list", action="store_true", help="List available character names and exit")
    parser.add_argument("--stop", action="store_true", help="Stop any running Cartoon Pets instance and exit")

    args = parser.parse_args(argv)
    resolved: List[str] = []
    for raw in args.characters:
        name = resolve_character_name(raw)
        if name is None:
            parser.error(f"Unknown character: {raw!r}. Run with --list to see available characters.")
        if name not in resolved:
            resolved.append(name)

    prog_name = os.path.basename(sys.argv[0])
    prog_stem = os.path.splitext(prog_name)[0].lower()
    prog_char = resolve_character_name(prog_stem)
    short_commands = {"pets", "doraemon", "shinchan", "hattori", "bheem", "keymon", "raju"}

    if prog_stem == "pets-stop":
        args.stop = True
    elif prog_stem == "pets" and not args.characters and not args.list and not args.stop:
        args.all = True

    if prog_stem in short_commands and not args.foreground and not args.list and not args.stop:
        args.detach = True

    if prog_char and prog_char not in resolved and not args.all:
        resolved.append(prog_char)

    if args.all:
        resolved = list(CHARACTERS.keys())
    elif not resolved and not args.list and not args.stop:
        resolved = ["doraemon"]

    args.resolved_characters = resolved
    return args


def _relaunch_detached(args: argparse.Namespace) -> int:
    state_dir().mkdir(parents=True, exist_ok=True)
    log_path = state_dir() / "cartoon-pets.log"
    script_path = str(Path(__file__).resolve())
    cmd = [sys.executable, script_path, *args.resolved_characters, "--foreground"]
    if args.no_panel:
        cmd.append("--no-panel")
    if args.interactive:
        cmd.append("--interactive")
    if args.speed != 1.0:
        cmd.extend(["--speed", str(args.speed)])
    env = dict(os.environ)
    if sys.platform.startswith("linux") and env.get("DISPLAY"):
        env["GDK_BACKEND"] = "x11"
    with open(log_path, "ab") as log_f, open(os.devnull, "rb") as devnull:
        proc = subprocess.Popen(
            cmd,
            stdin=devnull,
            stdout=log_f,
            stderr=log_f,
            env=env,
            start_new_session=True,
        )
    print(f"Cartoon Pets launched in background (PID {proc.pid}, log: {log_path})")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.list:
        for name, meta in CHARACTERS.items():
            print(f"{name:14s} - {meta['display_name']} ({meta['power_label']})")
        return 0
    if args.stop:
        count = stop_running_instances()
        print(f"Stopped {count} Cartoon Pets instance(s).")
        return 0
    if args.detach:
        return _relaunch_detached(args)

    _ensure_x11_backend_if_wayland()
    app = CartoonPetsApp(
        args.resolved_characters,
        show_panel=not args.no_panel,
        interactive=args.interactive,
        speed=args.speed,
    )
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

