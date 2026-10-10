"""Pakuje www/index.html → www/index.html.gz

  python tools/pack_www.py
"""

import gzip
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, "www")
SRC = os.path.join(WWW, "index.html")
DST = os.path.join(WWW, "index.html.gz")

NEEDED = (
    "index.html",
    "app.js",
    "file-manager.js",
    "gif-processor.js",
    "ui-manager.js",
    "gifuct-js.min.js",
)


def main():
    for n in NEEDED:
        p = os.path.join(WWW, n)
        if not os.path.isfile(p):
            raise SystemExit("missing %s" % p)
    with open(SRC, "rb") as f:
        data = f.read()
    with gzip.open(DST, "wb", compresslevel=9) as f:
        f.write(data)
    print("wrote %s (%d -> %d bytes)" % (DST, len(data), os.path.getsize(DST)))
    for n in NEEDED:
        if n == "index.html":
            continue
        print("  %s %d B" % (n, os.path.getsize(os.path.join(WWW, n))))


if __name__ == "__main__":
    main()
