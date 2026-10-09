"""Kompatybilność: draw_pgm → app.drawing."""

from app.drawing import draw_pgm, open_asset


def read_pgm_header(f):
    from app.drawing import _parse_pgm_header

    return _parse_pgm_header(f)
