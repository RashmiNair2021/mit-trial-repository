"""Week-1 gate: do the JHU-CROWD++ occlusion labels carry enough signal to train and evaluate on?

Usage: python jhu_label_audit.py /path/to/jhu_crowd_v2.0
Assumes one head per line, space separated: x y w h occlusion blur. Public loaders confirm the first
two columns; CHECK the rest, and what each occlusion code means, against the README in the download.
"""
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
for split in ("train", "val", "test"):
    heads, images, sizes = Counter(), Counter(), {}
    files = sorted((root / split / "gt").glob("*.txt"))
    for f in files:
        rows = [line.split() for line in f.read_text().splitlines() if line.strip()]
        bad = [r for r in rows if len(r) < 6]
        if bad:
            sys.exit(f"{f}: expected 6 columns, got {bad[0]}")
        codes = Counter(r[4] for r in rows)
        heads.update(codes)
        images.update(codes.keys())
        for r in rows:
            sizes.setdefault(r[4], []).append(float(r[2]))
    total = sum(heads.values())
    print(f"{split}: {len(files)} images, {total} heads")
    for code in sorted(heads):
        s = sorted(sizes[code])
        print(f"  code {code}: {heads[code]:>8} heads ({heads[code] / total:6.2%}), "
              f"in {images[code]} images, median head width {s[len(s) // 2]:.0f} px")
