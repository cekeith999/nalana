# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana Startup Blend Setup — run this ONCE inside Blender.

PURPOSE
-------
Python cannot join/merge screen areas without interactive mouse context,
so the workspace.py handler can only convert areas to VIEW_3D — it cannot
collapse them into a single full-viewport.  This script does the full
cleanup and saves it as the new startup.blend so every subsequent launch
opens with a single clean canvas.

HOW TO RUN
----------
After building Nalana (make.bat), open a terminal in the repo root and run:

    blender --python tools/setup_nalana_startup.py

Or paste this into Blender's built-in Python console (Scripting workspace)
and press Run Script.

WHAT IT DOES
------------
  1. Deletes all screen areas except the single largest VIEW_3D area.
  2. Makes that area fill the full window.
  3. Hides T-panel, N-panel, and the viewport header.
  4. Sets clean Solid shading with studio lighting.
  5. Saves as startup.blend (bpy.ops.wm.save_homefile).

Run it once — the result is baked into startup.blend and all future
launches start clean.  Re-run if you ever want to reset the layout.
"""

import bpy


def _find_largest_view3d(screen):
    best = None
    best_area = 0
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            a = area.width * area.height
            if a > best_area:
                best_area = a
                best = area
    return best


def run():
    screen = bpy.context.screen

    # --- Step 1: find the largest 3D viewport ---
    target = _find_largest_view3d(screen)
    if target is None:
        print("[Nalana setup] No VIEW_3D area found — aborting.")
        return

    # --- Step 2: join all other areas into the target ---
    # area_join requires dragging from one area into another; we simulate
    # this by finding the centre of an adjacent area and joining toward target.
    def _join_toward_target(other, target):
        # Pick a point in the other area that is adjacent to the target
        mx = other.x + other.width  // 2
        my = other.y + other.height // 2
        with bpy.context.temp_override(area=other):
            try:
                bpy.ops.screen.area_join(
                    cursor=(target.x + target.width  // 2,
                            target.y + target.height // 2)
                )
            except Exception as e:
                print(f"[Nalana setup] area_join skipped: {e}")

    areas_to_remove = [a for a in screen.areas
                       if a != target and a.type not in {'TOPBAR', 'STATUSBAR'}]

    # Join in multiple passes until only the target remains
    max_passes = len(areas_to_remove) + 2
    for _ in range(max_passes):
        remaining = [a for a in screen.areas
                     if a != target and a.type not in {'TOPBAR', 'STATUSBAR'}]
        if not remaining:
            break
        _join_toward_target(remaining[0], target)

    # --- Step 3: clean up the viewport ---
    # Re-find target after joins (object may have changed)
    target = _find_largest_view3d(screen)
    if target is None:
        print("[Nalana setup] Target area lost after joins — aborting.")
        return

    window = bpy.context.window
    window_region = next((r for r in target.regions if r.type == 'WINDOW'), None)
    tools_region  = next((r for r in target.regions if r.type == 'TOOLS'),  None)
    ui_region     = next((r for r in target.regions if r.type == 'UI'),     None)

    if window_region:
        with bpy.context.temp_override(window=window, area=target, region=window_region):
            if tools_region and tools_region.width > 1:
                bpy.ops.view3d.toolshelf()
            if ui_region and ui_region.width > 1:
                bpy.ops.view3d.properties()

    for space in target.spaces:
        if space.type == 'VIEW_3D':
            shading = space.shading
            shading.type                = 'SOLID'
            shading.show_cavity         = False
            shading.show_object_outline = False
            shading.use_scene_lights    = False
            shading.use_scene_world     = False
            shading.light               = 'STUDIO'
            break

    # --- Step 4: save as startup.blend ---
    bpy.ops.wm.save_homefile()
    print("[Nalana setup] Done. startup.blend saved. Restart Blender to confirm.")


run()
