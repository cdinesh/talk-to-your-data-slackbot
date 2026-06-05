"""Configure matplotlib for headless chart generation in Slack worker threads."""

from __future__ import annotations

import os

# Must be set before matplotlib is imported anywhere in the process.
os.environ.setdefault("MPLBACKEND", "Agg")


def configure_matplotlib_backend() -> None:
    """Use the non-interactive Agg backend (no macOS GUI / main-thread window)."""
    import matplotlib

    if "agg" not in matplotlib.get_backend().lower():
        matplotlib.use("Agg")
