# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana Bubble — Voice Interaction Element

Uses Blender's built-in SMOOTH_COLOR shader (guaranteed to work in 4.3+)
with a tessellated capsule geometry.  No custom GLSL compilation required.

Visual approach:
  Layer 1 — soft shadow ellipse (SMOOTH_COLOR, dark centre → transparent edge)
  Layer 2 — iridescent capsule  (SMOOTH_COLOR, white centre → pastel edges)
  Layer 3 — specular highlight  (SMOOTH_COLOR, white centre → transparent)
  Layer 4 — text (blf)

Iridescence animates by rotating vertex hues slowly over time.
The capsule is rebuilt each frame — at ~50 vertices this is trivial.

Bubble states — Phase 1 implements IDLE; others wired in Phase 2.
Public API: set_state(BubbleState), set_amplitude(float 0–1)
"""

import bpy
import blf
import gpu
import math
import time as _time
from enum import Enum
from gpu_extras.batch import batch_for_shader


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class BubbleState(Enum):
    IDLE      = "idle"
    LISTENING = "listening"
    THINKING  = "thinking"
    EXECUTING = "executing"
    COMPLETE  = "complete"


_state: BubbleState = BubbleState.IDLE
_amplitude: float   = 0.0

_PHRASES = [
    '"rotate the phone 45 degrees"',
    '"add a smooth subdivision"',
    '"make the surface more reflective"',
    '"scale it up by 2"',
    '"give it a matte finish"',
    '"duplicate and mirror this"',
    '"add a bevel to the edges"',
    '"move it 3 units to the right"',
    '"apply a clay material"',
    '"render a preview"',
]
_phrase_idx: int = 0
_draw_handler     = None


# ---------------------------------------------------------------------------
# Public API (called by voice pipeline — Phase 2)
# ---------------------------------------------------------------------------

def set_state(state: BubbleState) -> None:
    global _state
    _state = state
    _tag_redraw()


def set_amplitude(value: float) -> None:
    global _amplitude
    _amplitude = max(0.0, min(1.0, value))


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _hue_to_rgb_pastel(hue: float) -> tuple:
    """
    Convert hue (0–1) to a pastel RGB colour.
    HSV with S=0.24, V=1.0 — very low saturation keeps colours soft and
    pearl-like, matching the mockup (not neon/saturated).
    Returns (r, g, b).
    """
    hue = hue % 1.0
    s   = 0.24
    i   = int(hue * 6)
    f   = hue * 6 - i
    p   = 1.0 - s
    q   = 1.0 - s * f
    tv  = 1.0 - s * (1.0 - f)
    sectors = [
        (1.0, tv,  p),   # 0: red → yellow
        (q,   1.0, p),   # 1: yellow → green
        (p,   1.0, tv),  # 2: green → cyan
        (p,   q,   1.0), # 3: cyan → blue
        (tv,  p,   1.0), # 4: blue → magenta
        (1.0, p,   q),   # 5: magenta → red
    ]
    return sectors[i % 6]


def _make_capsule(cx: float, cy: float, w: float, h: float,
                  t: float = 0.0, n_cap: int = 24) -> tuple:
    """
    Build a filled iridescent capsule as a triangle fan.

    Centre vertex  = pearl white (opaque)
    Perimeter verts = pastel iridescent colours, animated by t (time)

    Returns (positions, colors, indices).
    """
    r        = h / 2.0
    half_body = w / 2.0 - r

    positions = []
    colors    = []
    indices   = []

    # ----------------------------------------------------------------
    # Two-ring triangle fan:
    #   Ring 0 (centre)    — pearl white,   index 0
    #   Ring 1 (inner, 58% radius) — near-white, transitions start
    #   Ring 2 (perimeter) — pastel iridescent
    #
    # The inner ring at 58% radius means ~58% of the visible surface
    # area is pure white/pearl, with colour only at the outer rim —
    # matching the mockup's pearl-dominant look.
    # ----------------------------------------------------------------

    # --- Centre ---
    positions.append((cx, cy))
    colors.append((1.0, 1.0, 1.0, 0.96))
    # centre is vertex 0

    inner_r_frac = 0.58   # inner ring at 58% of capsule radius

    def _perimeter_verts(radius_frac):
        """Return (positions_list, angles_list) for one ring at radius_frac."""
        rf = radius_frac
        verts, angles = [], []
        for i in range(n_cap + 1):
            a = math.pi * 0.5 + (i / n_cap) * math.pi
            x = cx - half_body * rf + r * rf * math.cos(a)
            y = cy                  + r * rf * math.sin(a)
            verts.append((x, y)); angles.append(a + math.pi)
        for i in range(n_cap + 1):
            a = -math.pi * 0.5 + (i / n_cap) * math.pi
            x = cx + half_body * rf + r * rf * math.cos(a)
            y = cy                  + r * rf * math.sin(a)
            verts.append((x, y)); angles.append(a)
        return verts, angles

    # --- Inner ring — near-white (very faint tint starts here) ---
    inner_verts, inner_angles = _perimeter_verts(inner_r_frac)
    inner_start = len(positions)
    for (x, y), angle in zip(inner_verts, inner_angles):
        positions.append((x, y))
        hue = (angle / (2 * math.pi) + t * 0.045) % 1.0
        r_c, g_c, b_c = _hue_to_rgb_pastel(hue)
        # Blend heavily toward white — only a breath of colour
        blend = 0.18
        colors.append((
            r_c * blend + 1.0 * (1 - blend),
            g_c * blend + 1.0 * (1 - blend),
            b_c * blend + 1.0 * (1 - blend),
            0.93,
        ))

    # --- Outer ring — full pastel iridescence ---
    outer_verts, outer_angles = _perimeter_verts(1.0)
    outer_start = len(positions)
    for (x, y), angle in zip(outer_verts, outer_angles):
        positions.append((x, y))
        hue = (angle / (2 * math.pi) + t * 0.045) % 1.0
        r_c, g_c, b_c = _hue_to_rgb_pastel(hue)
        colors.append((r_c, g_c, b_c, 0.80))

    n_ring = (n_cap + 1) * 2   # vertices per ring

    # Fan: centre → inner ring
    for i in range(n_ring - 1):
        indices.append((0, inner_start + i, inner_start + i + 1))
    indices.append((0, inner_start + n_ring - 1, inner_start))

    # Strip: inner ring → outer ring
    for i in range(n_ring - 1):
        a, b = inner_start + i, inner_start + i + 1
        c, d = outer_start + i, outer_start + i + 1
        indices.append((a, c, b))
        indices.append((b, c, d))
    # Close the strip
    a, b = inner_start + n_ring - 1, inner_start
    c, d = outer_start + n_ring - 1, outer_start
    indices.append((a, c, b))
    indices.append((b, c, d))

    return positions, colors, indices


def _make_ellipse(cx: float, cy: float, rw: float, rh: float,
                  centre_color: tuple, edge_alpha: float = 0.0,
                  n: int = 32) -> tuple:
    """
    Filled ellipse as a triangle fan.
    Colour interpolates from centre_color at centre to transparent at edge.
    Used for the drop shadow and the specular highlight.
    """
    positions = [(cx, cy)]
    colors    = [centre_color]

    edge_color = (centre_color[0], centre_color[1], centre_color[2], edge_alpha)
    for i in range(n):
        a = (i / n) * 2 * math.pi
        positions.append((cx + rw * math.cos(a), cy + rh * math.sin(a)))
        colors.append(edge_color)

    indices = []
    for i in range(n - 1):
        indices.append((0, i + 1, i + 2))
    indices.append((0, n, 1))

    return positions, colors, indices


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def _draw_smooth(positions, colors, indices) -> None:
    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
    batch  = batch_for_shader(
        shader, 'TRIS',
        {"pos": positions, "color": colors},
        indices=indices,
    )
    shader.bind()
    batch.draw(shader)


def _draw_text(cx: float, cy: float) -> None:
    fid    = 0
    phrase = _PHRASES[_phrase_idx]

    # "Try saying..."  — small, light grey
    blf.size(fid, 11)
    blf.color(fid, 0.38, 0.38, 0.40, 0.70)
    lw, lh = blf.dimensions(fid, "Try saying...")
    blf.position(fid, cx - lw / 2, cy + 5, 0)
    blf.draw(fid, "Try saying...")

    # Rotating phrase — larger, near-black
    blf.size(fid, 14)
    blf.color(fid, 0.10, 0.10, 0.12, 0.92)
    pw, ph = blf.dimensions(fid, phrase)
    blf.position(fid, cx - pw / 2, cy - ph - 2, 0)
    blf.draw(fid, phrase)


# ---------------------------------------------------------------------------
# Main draw callback
# ---------------------------------------------------------------------------

def _draw_bubble() -> None:
    context = bpy.context
    if not context:
        return
    region = getattr(context, 'region', None)
    if not region or region.type != 'WINDOW':
        return

    rw = region.width
    rh = region.height
    t  = _time.time()

    # DPI scale — Blender's POST_PIXEL coordinates are in physical pixels
    # but region.width is in logical (UI) units.  Multiply sizes by ui_scale
    # so the bubble renders at the correct physical size on all displays.
    try:
        ui_scale = bpy.context.preferences.system.ui_scale
    except Exception:
        ui_scale = 1.0

    # Bubble dimensions — wide capsule matching mockup proportions.
    # Target: ~40% of canvas width, no hard upper cap so it scales on large screens.
    base_w = max(380.0, rw * 0.40) * ui_scale
    base_h = 76.0 * ui_scale

    # Breathing pulse
    if _state == BubbleState.IDLE:
        pulse = 1.0 + 0.018 * math.sin(t * 1.0)
    elif _state == BubbleState.LISTENING:
        pulse = 1.0 + (0.055 + _amplitude * 0.07) * math.sin(t * 2.6)
    elif _state == BubbleState.EXECUTING:
        pulse = 1.0 + 0.038 * math.sin(t * 1.7)
    else:
        pulse = 1.0

    w  = base_w * pulse
    h  = base_h * pulse
    cx = rw / 2.0
    cy = 88.0        # pixels from bottom of viewport — floats above the floor

    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')

    # --- Layer 1: drop shadow ---
    # Wider than bubble, positioned below centre, soft Gaussian falloff.
    # Two-pass: large faint outer glow + smaller darker inner shadow.
    sw_outer = w * 1.05
    sw_inner = w * 0.70
    sh_outer = h * 0.30
    sh_inner = h * 0.18
    sy       = cy - h * 0.56

    outer_pos, outer_col, outer_idx = _make_ellipse(
        cx, sy, sw_outer / 2, sh_outer / 2,
        centre_color=(0.0, 0.0, 0.0, 0.12),
        edge_alpha=0.0,
    )
    _draw_smooth(outer_pos, outer_col, outer_idx)

    inner_pos, inner_col, inner_idx = _make_ellipse(
        cx, sy, sw_inner / 2, sh_inner / 2,
        centre_color=(0.0, 0.0, 0.0, 0.20),
        edge_alpha=0.0,
    )
    _draw_smooth(inner_pos, inner_col, inner_idx)

    # --- Layer 2: iridescent capsule body ---
    b_pos, b_col, b_idx = _make_capsule(cx, cy, w, h, t=t)
    _draw_smooth(b_pos, b_col, b_idx)

    # --- Layer 3: specular highlight (top-left of capsule) ---
    # Positioned at ~28% left of centre, ~38% above centre.
    # Width ~22% of bubble width, height ~40% of bubble height.
    # This creates the glassy "light hitting a curved surface" illusion.
    hx = cx - w * 0.28
    hy = cy + h * 0.38
    spec_pos, spec_col, spec_idx = _make_ellipse(
        hx, hy,
        w * 0.22,   # wider than before
        h * 0.40,   # taller than before — more visible
        centre_color=(1.0, 1.0, 1.0, 0.90),
        edge_alpha=0.0,
        n=24,
    )
    _draw_smooth(spec_pos, spec_col, spec_idx)

    gpu.state.blend_set('NONE')
    gpu.state.depth_test_set('LESS_EQUAL')

    # --- Layer 4: text ---
    if _state in (BubbleState.IDLE, BubbleState.COMPLETE):
        _draw_text(cx, cy)

    # Continuous redraw for smooth animation
    region.tag_redraw()


# ---------------------------------------------------------------------------
# Phrase rotation timer
# ---------------------------------------------------------------------------

def _advance_phrase() -> float:
    global _phrase_idx
    _phrase_idx = (_phrase_idx + 1) % len(_PHRASES)
    _tag_redraw()
    return 4.0


def _tag_redraw() -> None:
    try:
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register() -> None:
    global _draw_handler
    if _draw_handler is not None:
        return

    _draw_handler = bpy.types.SpaceView3D.draw_handler_add(
        _draw_bubble, (), 'WINDOW', 'POST_PIXEL'
    )
    if not bpy.app.timers.is_registered(_advance_phrase):
        bpy.app.timers.register(_advance_phrase, first_interval=4.0, persistent=True)


def unregister() -> None:
    global _draw_handler
    if _draw_handler is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handler, 'WINDOW')
        _draw_handler = None
    if bpy.app.timers.is_registered(_advance_phrase):
        bpy.app.timers.unregister(_advance_phrase)
