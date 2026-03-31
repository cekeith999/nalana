# Nalana — Setup & Recovery Guide

This document is the single source of truth for getting back to a working state
after a machine wipe or on a new machine. Follow steps in order. Do not skip.

---

## What Lives Where

| What | Where | Survives wipe? |
|---|---|---|
| Nalana source files | github.com/cekeith999/nalana | YES |
| Context document | In this repo: `Nalana_ClaudeCode_Context_Doc.md` | YES |
| Build output (blender.exe) | `C:\build_windows_x64_vc17_Release\` | NO — rebuild needed |
| Precompiled libraries | `C:\nalana\lib\windows_x64\` | NO — re-download needed |
| Visual Studio | Installed on machine | NO — reinstall needed |

**Recovery time estimate:** 2–3 hours (mostly waiting, not active work)

---

## Step 1 — Install Visual Studio 2022 (30 min)

Run in PowerShell or CMD:
```
winget install Microsoft.VisualStudio.2022.Community --override "--add Microsoft.VisualStudio.Workload.NativeDesktop --includeRecommended"
```

Or download from visualstudio.microsoft.com and select **"Desktop development with C++"** workload.

This also installs CMake and Ninja. No separate installs needed.

---

## Step 2 — Clone Blender 4.3.0 source (5 min)

In a regular Command Prompt (not VS yet):

```cmd
git clone https://github.com/blender/blender.git C:\nalana --branch v4.3.0 --single-branch --depth=1
```

---

## Step 3 — Overlay the Nalana files (2 min)

```cmd
git clone https://github.com/cekeith999/nalana.git C:\nalana-overlay

xcopy /E /Y C:\nalana-overlay\scripts C:\nalana\scripts\
xcopy /E /Y C:\nalana-overlay\tools   C:\nalana\tools\
copy C:\nalana-overlay\SETUP.md C:\nalana\
copy C:\nalana-overlay\Nalana_ClaudeCode_Context_Doc.md C:\nalana\
```

---

## Step 4 — Apply the C++ build fix (1 min)

Open `C:\nalana\intern\cycles\util\profiling.cpp` in any text editor.

Find this block near the top:
```cpp
#include "util/foreach.h"
#include "util/set.h"
```

Add one line immediately after it:
```cpp
#include <chrono>
```

Save the file.

> This fixes a MSVC 14.44 build error. The implicit `<chrono>` inclusion
> via `<thread>` was removed in that compiler version.

---

## Step 5 — Download precompiled libraries (30–90 min, ~20GB)

Open **Developer Command Prompt for VS 2022** as **Administrator** and run:

```cmd
cd C:\nalana
make.bat update
```

When it asks to download libraries — type `Y`.
It will appear to hang after showing 100% — this is normal. Do not interrupt.

---

## Step 6 — Compile (30–60 min)

Still in the **Developer Command Prompt for VS 2022** as **Administrator**:

```cmd
cd C:\nalana
make.bat
```

When complete you will see:
```
Build succeeded.
    0 Warning(s)
    0 Error(s)
```

The binary will be at: `C:\build_windows_x64_vc17_Release\bin\Release\blender.exe`

Launch it to confirm Nalana opens with the custom UI.

---

## Step 7 — Install Claude Code (5 min)

First install Node.js if not present: https://nodejs.org (LTS version)

Then in any terminal:
```cmd
npm install -g @anthropic-ai/claude-code
```

Log in:
```cmd
claude
```

It will prompt you to authenticate with your Anthropic account in the browser.

---

## Step 8 — Resume work

Open a terminal in the Blender source root and start a session:

```cmd
cd C:\nalana
claude
```

Then say: **"Resume Nalana Phase 1 from memory."**

Claude will read the project memory and pick up exactly where we left off.

---

## Known Build Fixes Already Applied

| File | Fix | Reason |
|---|---|---|
| `intern/cycles/util/profiling.cpp` | Added `#include <chrono>` | MSVC 14.44 removed implicit chrono inclusion via `<thread>` |

---

## Important Rules (do not skip reading)

- **Never touch** the voice pipeline, command library, RPC bridge, or bpy.ops mappings
- The full rules are in `Nalana_ClaudeCode_Context_Doc.md`
