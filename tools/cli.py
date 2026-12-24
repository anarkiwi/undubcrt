"""The command line the tools share."""

from __future__ import annotations

import argparse
from pathlib import Path


def parser(doc: str, out: str | None = None) -> argparse.ArgumentParser:
    """A parser described by ``doc``, with ``--crt`` and, given its default, ``--out``."""
    made = argparse.ArgumentParser(
        description=doc, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    made.add_argument("--crt", type=Path, default=Path("dubcrt.crt"))
    if out:
        made.add_argument("--out", type=Path, default=Path(out))
    return made


def directory(path: Path) -> Path:
    """``path``, made if it is not there."""
    path.mkdir(parents=True, exist_ok=True)
    return path
