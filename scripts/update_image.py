#!/usr/bin/env python3
"""Update the application image reference inside a Kubernetes manifest.

Used by the Jenkins GitOps stage.  Only the LinkPulse application container is
rewritten; database images and probes are left untouched.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

IMAGE_LINE = re.compile(r"^(\s*)image:\s*\S+\s*$")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()

    lines = args.file.read_text(encoding="utf-8").splitlines(keepends=True)
    changed = False
    inside_app = False

    for index, line in enumerate(lines):
        if re.match(r"^\s*-\s*name:\s*app\s*$", line):
            inside_app = True
        elif re.match(r"^\s*-\s*name:\s*\S+", line) and inside_app:
            inside_app = False

        if inside_app and IMAGE_LINE.match(line):
            prefix = IMAGE_LINE.match(line).group(1)
            newline = f"{prefix}image: {args.image}\n"
            if newline != line:
                lines[index] = newline
                changed = True
            break

    if not changed:
        print("image already current")
        return 0

    args.file.write_text("".join(lines), encoding="utf-8")
    print(f"updated {args.file} -> {args.image}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
