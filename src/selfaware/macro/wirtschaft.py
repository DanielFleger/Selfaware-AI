# -*- coding: utf-8 -*-
"""Old name of selfaware.macro.economy (English stage 2, #367; Daniel 29.11.2026 12:39 "kompletter Code/Bezeichnungen auf
English", 16:54 "Liste fertig machen"). The old import path stays valid: this module IS economy (same object), so
module state and monkeypatching keep working. New code imports selfaware.macro.economy."""

import sys

from selfaware.macro import economy as _economy

sys.modules[__name__] = _economy
