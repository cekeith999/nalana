# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Nalana Audio — Placeholder hooks for all sound trigger points.

Every significant UI state has a named hook here.  Audio assets are not
finalized — these functions are intentionally no-ops until real sound files
are dropped in.  The calling code must NEVER be changed to add sound; only
the implementations below need to change.

Hook map:
  play_app_open()          — Signature opening cue (choir / angelic build)
  play_app_close()         — Mirror of opening, resolution not cutoff
  play_listening()         — Soft activation tone when Bubble activates
  play_thinking()          — Initial cue when liquid-ball state begins
  play_execution_complete()— Clean confident resolution tone
  play_toolbar_click()     — Subtle tactile click
  play_working_ambient()   — Optional ambient layer during long execution
"""

import bpy


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _play(filepath: str) -> None:
    """Load and play a sound file.  No-op if file does not exist yet."""
    # PLACEHOLDER — swap in aud / bpy.ops.sound when assets are ready.
    pass


# ---------------------------------------------------------------------------
# Public hook API — call these from UI code, never inline sound logic
# ---------------------------------------------------------------------------

def play_app_open() -> None:
    """PLACEHOLDER: App opening — signature sound."""
    _play("nalana_open.wav")


def play_app_close() -> None:
    """PLACEHOLDER: App closing — resolution, not cutoff."""
    _play("nalana_close.wav")


def play_listening() -> None:
    """PLACEHOLDER: Bubble activates — soft activation tone."""
    _play("nalana_listen.wav")


def play_thinking() -> None:
    """PLACEHOLDER: LLM fallback begins — flowing, organic cue."""
    _play("nalana_think.wav")


def play_execution_complete() -> None:
    """PLACEHOLDER: Work done — clean confident tone."""
    _play("nalana_done.wav")


def play_toolbar_click() -> None:
    """PLACEHOLDER: Toolbar item pressed — subtle tactile click."""
    _play("nalana_click.wav")


def play_working_ambient() -> None:
    """PLACEHOLDER: Long execution — optional ambient generative layer."""
    _play("nalana_ambient.wav")


# ---------------------------------------------------------------------------
# Module registration
# ---------------------------------------------------------------------------

def register() -> None:
    pass  # No Blender classes to register — hooks are plain functions.


def unregister() -> None:
    pass
