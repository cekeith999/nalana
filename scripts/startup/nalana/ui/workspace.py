# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana Workspace Setup

Runs on every launch via load_factory_startup_post.

Actions:
  1. Apply Blender Light theme (light chrome)
  2. Set topbar background to match canvas so it visually disappears
  3. Hide left toolbar, viewport header, HUD, navigation gizmo using
     direct space properties (NOT operators — operators fail in handler ctx)
  4. Hide status bar
  5. Set warm light grey viewport background + clean studio shading
  6. Convert non-3D areas to VIEW_3D (best-effort; run
     tools/setup_nalana_startup.py once for a proper single-pane layout)
"""

import os
import bpy

# Near-white warm canvas — #F6F5F3, matches Nalana reference mockup.
# Previous value (0.945, 0.941, 0.933) read as noticeably grey.
# Mockup background is almost pure white with just the faintest warmth.
_CANVAS_COLOR = (0.962, 0.960, 0.956)


def _apply_light_theme() -> None:
    for preset_dir in bpy.utils.preset_paths("interface_theme"):
        for fname in ("Blender Light.xml", "blender_light.xml"):
            path = os.path.join(preset_dir, fname)
            if os.path.exists(path):
                try:
                    bpy.ops.script.execute_preset(
                        filepath=path,
                        menu_idname="USERPREF_MT_interface_color_presets",
                    )
                except Exception:
                    pass
                return


def _blend_topbar_into_canvas() -> None:
    """
    Set the TOPBAR header background to match the canvas colour so it
    visually disappears — the pill GPU overlay then provides the only
    visible nav chrome.
    """
    try:
        theme = bpy.context.preferences.themes[0]
        r, g, b = _CANVAS_COLOR
        # space.header / space.back control the TOPBAR area bg
        tb = theme.topbar.space
        tb.header       = (r, g, b, 1.0)
        tb.back         = (r, g, b, 1.0)
        tb.header_text  = (0.18, 0.18, 0.20, 1.0)   # keep text readable
    except Exception:
        pass


@bpy.app.handlers.persistent
def _nalana_workspace_setup(scene, depsgraph=None):
    _apply_light_theme()
    _blend_topbar_into_canvas()

    wm = bpy.context.window_manager
    if not wm.windows:
        return

    window = wm.windows[0]
    screen = window.screen

    # Hide status bar (the thin bar at the very bottom of the window)
    screen.show_statusbar = False

    # Convert non-essential areas to VIEW_3D
    for area in screen.areas:
        if area.type not in {'VIEW_3D', 'TOPBAR', 'STATUSBAR'}:
            area.type = 'VIEW_3D'

    # Per-viewport cleanup — use direct space properties, not operators
    for area in screen.areas:
        if area.type != 'VIEW_3D':
            continue

        for space in area.spaces:
            if space.type != 'VIEW_3D':
                continue

            # --- Hide all Blender chrome panels ---
            space.show_region_toolbar   = False   # T-panel (left toolbar)
            space.show_region_ui        = False   # N-panel (right sidebar)
            space.show_region_header    = False   # viewport header (Object Mode bar)
            space.show_region_hud       = False   # last-operator HUD

            # Navigation gizmo (coloured axis indicator top-right)
            space.show_gizmo            = False

            # --- Shading: clean studio solid ---
            shading = space.shading
            if shading.type not in {'SOLID', 'RENDERED'}:
                shading.type = 'SOLID'
            shading.show_cavity         = False
            shading.show_object_outline = False
            shading.use_scene_lights    = False
            shading.use_scene_world     = False
            shading.light               = 'STUDIO'
            shading.show_xray           = False

            # Warm light grey canvas
            shading.background_type  = 'VIEWPORT'
            shading.background_color = _CANVAS_COLOR

            # --- Overlay: hide grid, axes, cursor, origins ---
            ov = space.overlay
            ov.show_floor             = False
            ov.show_axis_x            = False
            ov.show_axis_y            = False
            ov.show_axis_z            = False
            ov.show_cursor            = False
            ov.show_object_origins    = False
            ov.show_stats             = False
            ov.show_text              = False
            ov.show_extras            = False   # hides camera/light wireframes
            ov.show_relationship_lines = False

            break   # only touch the first (active) space per area


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register() -> None:
    if _nalana_workspace_setup not in bpy.app.handlers.load_factory_startup_post:
        bpy.app.handlers.load_factory_startup_post.append(_nalana_workspace_setup)


def unregister() -> None:
    if _nalana_workspace_setup in bpy.app.handlers.load_factory_startup_post:
        bpy.app.handlers.load_factory_startup_post.remove(_nalana_workspace_setup)
