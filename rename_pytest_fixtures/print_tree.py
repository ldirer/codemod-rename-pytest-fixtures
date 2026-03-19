import argparse
from collections.abc import Sequence
from pathlib import Path

import libcst as cst
from libcst.display import dump


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Parse a Python file and print its CST.")
    parser.add_argument("path", type=str, help="Path to the Python file to parse.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    source = Path(args.path).read_text(encoding="utf-8")
    source_tree = cst.parse_module(source)

    print(dump(source_tree))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
