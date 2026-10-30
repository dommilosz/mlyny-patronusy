"""Pakuje www/*.html i www/*.js → *.gz

  python tools/pack_www.py
"""

import gzip
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, "www")

SOURCES = (
    "index.html",
    "app.js",
    "file-manager.js",
    "gif-processor.js",
    "ui-manager.js",
    "gifuct-js.min.js",
    "cam-wifi.js",
)


def pack_one(name):
    src = os.path.join(WWW, name)
    dst = src + ".gz"
    with open(src, "rb") as f:
        data = f.read()
    with gzip.open(dst, "wb", compresslevel=9) as f:
        f.write(data)
    print("  %s  %d -> %d B" % (name + ".gz", len(data), os.path.getsize(dst)))
    return dst


def main():
    print("pack_www ->", WWW)
    for n in SOURCES:
        p = os.path.join(WWW, n)
        if not os.path.isfile(p):
            raise SystemExit("missing %s" % p)
    for n in SOURCES:
        pack_one(n)
    print("done")


if __name__ == "__main__":
    main()
