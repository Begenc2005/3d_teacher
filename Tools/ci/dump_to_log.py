"""Dosyaları CI günlüğüne "@@B64 <yol> <i>/<n> <veri>" satırları olarak yazar (extract_log_files.py geri kurar).

  python3 Tools/ci/dump_to_log.py <kök_dizin> <günlükteki_önek> <dosya>...
Yol günlüğe <önek>/<kök_dizine göre yol> olarak yazılır.
"""
import base64
import os
import sys

CHUNK = 3000


def main(root, prefix, files):
    for f in files:
        rel = prefix + "/" + os.path.relpath(f, root).replace(os.sep, "/")
        with open(f, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        n = (len(b64) + CHUNK - 1) // CHUNK
        for i in range(n):
            print("@@B64 %s %d/%d %s" % (rel, i + 1, n, b64[i * CHUNK:(i + 1) * CHUNK]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
