"""Replay of published stuck/loop detectors on the recorded Wiggum Break loops.

No model is called anywhere in this package. The two upstream packages print
a banner on import; it is switched off here, before they are imported.
"""

import os

os.environ.setdefault("OPENHANDS_SUPPRESS_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
