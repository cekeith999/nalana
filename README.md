# Nalana

AI-first 3D creation tool built on Blender 4.3.

This repo contains the Nalana-specific source files (Python UI layer + one C++ fix) that are overlaid onto a stock Blender 4.3.0 source tree. See **SETUP.md** for full recovery instructions.

## What's in this repo

```
scripts/startup/nalana/     — auto-loaded Python UI module
  ui/bubble.py              — iridescent voice Bubble element
  ui/top_nav.py             — floating pill nav bar
  ui/workspace.py           — workspace setup handler
  audio/__init__.py         — audio hooks (Phase 2)

tools/setup_nalana_startup.py  — one-shot layout collapse script

patches/profiling_chrono.patch — MSVC 14.44 build fix
SETUP.md                       — full recovery guide
Nalana_ClaudeCode_Context_Doc.md — full project context
```

## Current phase

**Phase 1 — UI Shell** (in progress)
- Single full-canvas 3D viewport
- Floating frosted pill nav bar (File / Edit / View / Add / Object / Render / Voice)
- Iridescent animated Bubble voice element
