# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana Top Navigation Bar

Drawn entirely as a VIEW_3D POST_PIXEL overlay — same space as the Bubble,
so the coordinate system is reliable and the pill renders correctly.

The Blender TOPBAR is hidden (screen.show_topbar = False) so the viewport
fills the window.  The pill floats at the top of the viewport.

Layout:
  [folder icon]   [ File  Edit  View  Add  Object  Render  |  Voice ]   [avatar]
  far-left anchor        centered frosted pill                         far-right

Interactivity:
  NALANA_OT_nav_modal — persistent modal operator that intercepts left-clicks
  in the pill area and calls bpy.ops.wm.call_menu for the appropriate menu.
  Runs continuously at pass-through (does not consume other events).
"""

import bpy
import blf
import gpu
import math
from gpu_extras.batch import batch_for_shader
from bpy.types import Menu, Operator


# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------

_PILL_H        = 38.0    # pill height in px
_PILL_MARGIN_Y = 10.0    # gap between pill centre and top of viewport
_FONT_SIZE     = 13      # nav label font size
_ITEM_GAP      = 22.0    # horizontal space between label centres
_PILL_PAD_X    = 28.0    # left/right internal padding inside pill
_VOICE_GAP     = 14.0    # extra gap before the Voice separator

# Populated each draw frame; read by the modal for hit-testing
# Each entry: (x_min, x_max, menu_id_or_op, is_operator)
_nav_hit_rects: list = []

_NAV_ITEMS = [
    ("File",   "NALANA_MT_file",        False),
    ("Edit",   "NALANA_MT_edit",        False),
    ("View",   "NALANA_MT_view",        False),
    ("Add",    "NALANA_MT_add",         False),
    ("Object", "NALANA_MT_object",      False),
    ("Render", "NALANA_MT_render",      False),
    ("Voice",  "nalana.toggle_voice",   True),
]


# ---------------------------------------------------------------------------
# Nav menus
# ---------------------------------------------------------------------------

class NALANA_MT_file(Menu):
    bl_idname = "NALANA_MT_file"
    bl_label  = "File"

    def draw(self, context):
        L = self.layout
        L.operator("wm.read_homefile",    text="New",      icon='FILE_NEW')
        L.operator("wm.open_mainfile",    text="Open…",    icon='FILE_FOLDER')
        L.separator()
        L.operator("wm.save_mainfile",    text="Save",     icon='FILE_TICK')
        L.operator("wm.save_as_mainfile", text="Save As…", icon='FILE_BLANK')
        L.separator()
        L.operator("wm.quit_blender",     text="Quit",     icon='QUIT')


class NALANA_MT_edit(Menu):
    bl_idname = "NALANA_MT_edit"
    bl_label  = "Edit"

    def draw(self, context):
        L = self.layout
        L.operator("ed.undo",              text="Undo",         icon='LOOP_BACK')
        L.operator("ed.redo",              text="Redo",         icon='LOOP_FORWARDS')
        L.separator()
        L.operator("screen.userpref_show", text="Preferences…", icon='PREFERENCES')


class NALANA_MT_view(Menu):
    bl_idname = "NALANA_MT_view"
    bl_label  = "View"

    def draw(self, context):
        L = self.layout
        if context.area and context.area.type == 'VIEW_3D':
            L.menu("VIEW3D_MT_view", text="3D View")
            L.separator()
        L.operator("screen.screen_full_area", text="Fullscreen Toggle",
                   icon='FULLSCREEN_ENTER')


class NALANA_MT_add(Menu):
    bl_idname = "NALANA_MT_add"
    bl_label  = "Add"

    def draw(self, context):
        self.layout.menu("VIEW3D_MT_add", text="Add Object")


class NALANA_MT_object(Menu):
    bl_idname = "NALANA_MT_object"
    bl_label  = "Object"

    def draw(self, context):
        L = self.layout
        L.menu("VIEW3D_MT_object",       text="Object")
        L.menu("VIEW3D_MT_object_apply", text="Apply")
        L.separator()
        L.operator("object.delete", text="Delete", icon='X')


class NALANA_MT_render(Menu):
    bl_idname = "NALANA_MT_render"
    bl_label  = "Render"

    def draw(self, context):
        L = self.layout
        L.operator("render.render", text="Render Image",
                   icon='RENDER_STILL').animation = False
        L.operator("render.render", text="Render Animation",
                   icon='RENDER_ANIMATION').animation = True
        L.separator()
        L.operator("render.view_show", text="View Render", icon='IMAGE_BACKGROUND')


# ---------------------------------------------------------------------------
# Voice toggle operator
# ---------------------------------------------------------------------------

class NALANA_OT_toggle_voice(Operator):
    """Activate Nalana voice input (Iris)"""
    bl_idname  = "nalana.toggle_voice"
    bl_label   = "Voice"
    bl_options = {'REGISTER'}

    def execute(self, context):
        self.report({'INFO'}, "Nalana voice — pipeline not yet connected")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Modal nav click handler
# ---------------------------------------------------------------------------

class NALANA_OT_nav_modal(Operator):
    """Persistent modal that intercepts clicks on the Nalana nav pill."""
    bl_idname  = "nalana.nav_modal"
    bl_label   = "Nalana Nav"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if (event.type == 'LEFTMOUSE'
                and event.value == 'PRESS'
                and context.area
                and context.area.type == 'VIEW_3D'):

            mx = event.mouse_region_x
            my = event.mouse_region_y
            rh = context.region.height if context.region else 0

            # Check if click is vertically inside the pill
            pill_cy = rh - _PILL_H / 2 - _PILL_MARGIN_Y
            if abs(my - pill_cy) <= _PILL_H / 2 + 4:
                for x_min, x_max, action, is_op in _nav_hit_rects:
                    if x_min <= mx <= x_max:
                        if is_op:
                            try:
                                bpy.ops.nalana.toggle_voice('INVOKE_DEFAULT')
                            except Exception:
                                pass
                        else:
                            try:
                                bpy.ops.wm.call_menu(name=action)
                            except Exception:
                                pass
                        return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}

    def cancel(self, context):
        return {'CANCELLED'}


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _make_capsule(cx, cy, w, h, centre_color, edge_color, n_cap=20):
    r         = h / 2.0
    half_body = w / 2.0 - r
    positions = [(cx, cy)]
    colors    = [centre_color]

    perimeter = []
    for i in range(n_cap + 1):
        a = math.pi * 0.5 + (i / n_cap) * math.pi
        perimeter.append((cx - half_body + r * math.cos(a),
                          cy             + r * math.sin(a)))
    for i in range(n_cap + 1):
        a = -math.pi * 0.5 + (i / n_cap) * math.pi
        perimeter.append((cx + half_body + r * math.cos(a),
                          cy             + r * math.sin(a)))

    for p in perimeter:
        positions.append(p)
        colors.append(edge_color)

    n = len(perimeter)
    indices = []
    for i in range(n - 1):
        indices.append((0, i + 1, i + 2))
    indices.append((0, n, 1))
    return positions, colors, indices


def _draw_smooth(positions, colors, indices):
    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
    batch  = batch_for_shader(shader, 'TRIS',
                               {"pos": positions, "color": colors},
                               indices=indices)
    shader.bind()
    batch.draw(shader)


# ---------------------------------------------------------------------------
# Nav pill draw callback (VIEW_3D POST_PIXEL)
# ---------------------------------------------------------------------------

def _draw_nav_pill() -> None:
    global _nav_hit_rects

    context = bpy.context
    if not context:
        return
    region = getattr(context, 'region', None)
    if not region or region.type != 'WINDOW':
        return

    rw = region.width
    rh = region.height

    try:
        ui_scale = bpy.context.preferences.system.ui_scale
    except Exception:
        ui_scale = 1.0

    pill_h  = _PILL_H  * ui_scale
    font_sz = max(11, int(_FONT_SIZE * ui_scale))
    item_gap = _ITEM_GAP * ui_scale
    pill_pad = _PILL_PAD_X * ui_scale
    voice_gap = _VOICE_GAP * ui_scale

    pill_cy = rh - pill_h / 2 - _PILL_MARGIN_Y * ui_scale

    # --- Measure text widths ---
    blf.size(0, font_sz)
    label_widths = []
    for label, _, _ in _NAV_ITEMS:
        w, _ = blf.dimensions(0, label)
        label_widths.append(w)

    # Total content width: sum of label widths + gaps (+ extra before Voice)
    total_w = sum(label_widths) + item_gap * (len(_NAV_ITEMS) - 2) + voice_gap
    pill_w  = total_w + pill_pad * 2

    pill_cx = rw / 2.0

    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')

    # --- Pill shadow ---
    s_pos, s_col, s_idx = _make_capsule(
        pill_cx, pill_cy - pill_h * 0.45,
        pill_w * 0.92, pill_h * 0.28,
        (0.0, 0.0, 0.0, 0.10), (0.0, 0.0, 0.0, 0.0),
    )
    _draw_smooth(s_pos, s_col, s_idx)

    # --- Pill background (frosted white) ---
    p_pos, p_col, p_idx = _make_capsule(
        pill_cx, pill_cy, pill_w, pill_h,
        (1.0, 1.0, 1.0, 0.94),
        (0.92, 0.92, 0.93, 0.82),
    )
    _draw_smooth(p_pos, p_col, p_idx)

    gpu.state.blend_set('NONE')
    gpu.state.depth_test_set('LESS_EQUAL')

    # --- File folder icon (far left) ---
    icon_x = pill_cx - pill_w / 2 - 48 * ui_scale
    blf.size(0, font_sz)
    blf.color(0, 0.30, 0.30, 0.32, 0.90)
    fi_w, fi_h = blf.dimensions(0, "⊡")
    blf.position(0, icon_x - fi_w / 2, pill_cy - fi_h / 2, 0)
    blf.draw(0, "⊡")

    # --- Nav labels ---
    _nav_hit_rects = []
    x = pill_cx - total_w / 2

    for i, (label, action, is_op) in enumerate(_NAV_ITEMS):
        lw = label_widths[i]

        # Separator gap before Voice
        if label == "Voice":
            x += voice_gap - item_gap   # replace the standard gap

        # Hit rect for this item
        pad = item_gap * 0.5
        _nav_hit_rects.append((x - pad, x + lw + pad, action, is_op))

        # Label colour — Voice is slightly darker to suggest interactivity
        if label == "Voice":
            blf.color(0, 0.18, 0.18, 0.20, 0.95)
        else:
            blf.color(0, 0.22, 0.22, 0.24, 0.88)

        _, lh = blf.dimensions(0, label)
        blf.position(0, x, pill_cy - lh / 2 + 1, 0)
        blf.draw(0, label)

        x += lw + item_gap

    # --- Avatar placeholder (far right) ---
    av_cx  = pill_cx + pill_w / 2 + 48 * ui_scale
    av_r   = 13 * ui_scale
    av_pos, av_col, av_idx = _make_capsule(
        av_cx, pill_cy, av_r * 2, av_r * 2,
        (0.75, 0.72, 0.70, 0.90),
        (0.60, 0.58, 0.56, 0.90),
        n_cap=16,
    )
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    _draw_smooth(av_pos, av_col, av_idx)
    gpu.state.blend_set('NONE')
    gpu.state.depth_test_set('LESS_EQUAL')


# ---------------------------------------------------------------------------
# Startup helpers
# ---------------------------------------------------------------------------

_draw_handler = None


def _start_modal():
    """Start the nav modal on a 0.3s delay so Blender is fully initialised."""
    try:
        wm = bpy.context.window_manager
        for window in wm.windows:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    region = next(
                        (r for r in area.regions if r.type == 'WINDOW'), None
                    )
                    if region:
                        with bpy.context.temp_override(
                            window=window, area=area, region=region
                        ):
                            bpy.ops.nalana.nav_modal('INVOKE_DEFAULT')
                        return
    except Exception as e:
        print(f"[Nalana] nav modal start failed: {e}")


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

_classes = (
    NALANA_MT_file,
    NALANA_MT_edit,
    NALANA_MT_view,
    NALANA_MT_add,
    NALANA_MT_object,
    NALANA_MT_render,
    NALANA_OT_toggle_voice,
    NALANA_OT_nav_modal,
)


def register() -> None:
    global _draw_handler

    for cls in _classes:
        bpy.utils.register_class(cls)

    # VIEW_3D draw handler — pill rendered here where coords are reliable
    if _draw_handler is None:
        _draw_handler = bpy.types.SpaceView3D.draw_handler_add(
            _draw_nav_pill, (), 'WINDOW', 'POST_PIXEL'
        )

    # Hide the Blender topbar so viewport fills the full window
    try:
        for window in bpy.context.window_manager.windows:
            window.screen.show_topbar = False
    except Exception:
        pass

    # Start click-handler modal after a short delay
    if not bpy.app.timers.is_registered(_start_modal):
        bpy.app.timers.register(_start_modal, first_interval=0.3, persistent=False)


def unregister() -> None:
    global _draw_handler

    if _draw_handler is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handler, 'WINDOW')
        _draw_handler = None

    if bpy.app.timers.is_registered(_start_modal):
        bpy.app.timers.unregister(_start_modal)

    # Restore topbar
    try:
        for window in bpy.context.window_manager.windows:
            window.screen.show_topbar = True
    except Exception:
        pass

    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
