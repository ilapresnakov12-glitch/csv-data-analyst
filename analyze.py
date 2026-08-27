"""Compatibility launcher for the original root-level analyzer entry point."""

from scripts.analyze import main, summarize_csv

__all__ = ["main", "summarize_csv"]


if __name__ == "__main__":
    raise SystemExit(main())
