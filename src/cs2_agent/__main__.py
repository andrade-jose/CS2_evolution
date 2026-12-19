"""Permite executar o pacote via `python -m cs2_agent`."""

from __future__ import annotations

import sys

from cs2_agent.cli import main

if __name__ == "__main__":
    sys.exit(main())
