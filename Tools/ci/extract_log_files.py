"""CI günlüğündeki "@@B64 <yol> <i>/<n> <veri>" satırlarından dosyaları geri kurar.

Artefakt indirilemeyen ortamlar için (TeacherAnimationTests.DumpToLog):
  gh api repos/<sahip>/<depo>/actions/jobs/<iş>/logs > ci.log
  python3 Tools/ci/extract_log_files.py ci.log <çıktı_dizini>
"""
import base64
import os
import re
import sys

PAT = re.compile(r"@@B64 (\S+) (\d+)/(\d+) ([A-Za-z0-9+/=]+)")


def main(log, out):
    parts = {}
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = PAT.search(line)
            if m:
                path, i, n, data = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
                parts.setdefault(path, [n, {}])[1][i] = data
    for path, (n, chunks) in sorted(parts.items()):
        if len(chunks) != n:
            print("EKSİK %s: %d/%d parça" % (path, len(chunks), n))
            continue
        if os.path.isabs(path) or ".." in path.split("/"):
            print("ATLANDI %s" % path)
            continue
        dst = os.path.join(out, path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(base64.b64decode("".join(chunks[k] for k in range(1, n + 1))))
        print("%s (%d bayt)" % (dst, os.path.getsize(dst)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
