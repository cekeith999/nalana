# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana — AI-First Blender UI
Phase 1: UI Shell

Auto-loaded by Blender at startup (scripts/startup/ packages are imported
on every launch — no addon enable required).

Sub-modules:
  ui/         — top nav, Bubble voice element, workspace layout
  audio/      — placeholder audio hooks for all sound trigger points
"""

from . import ui
from . import audio


def register():
    ui.register()
    audio.register()


def unregister():
    ui.unregister()
    audio.unregister()


# Startup modules run at import time — call register directly.
register()
