# SPDX-FileCopyrightText: 2026 Clarence Keith / Nalana
#
# SPDX-License-Identifier: GPL-2.0-or-later

from . import top_nav
from . import bubble
from . import workspace


def register() -> None:
    workspace.register()   # layout handler first — sets up regions
    top_nav.register()     # then override the topbar
    bubble.register()      # then add the Bubble draw handler


def unregister() -> None:
    bubble.unregister()
    top_nav.unregister()
    workspace.unregister()
