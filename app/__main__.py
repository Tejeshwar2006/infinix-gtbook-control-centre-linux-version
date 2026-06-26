"""Entry point for ``python -m app``."""
from __future__ import annotations

import os
import sys


def main() -> int:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from gtctl_tui import GtctlApp

    app = GtctlApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
