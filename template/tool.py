import argparse
import os
import re

import libcst as cst
from libcst import CSTVisitorT

from .transformer import SQLAlchemyV2SyntaxTransformer
from .transformer import TransformError


def transform_file(visitor: CSTVisitorT, filename: str) -> None:
    with open(filename) as python_file:
        python_source = python_file.read()

    try:
        source_tree = cst.parse_module(python_source)
    except Exception as e:
        print(f"{filename} failed parse: {e!s}")
        return

    try:
        visited_tree = source_tree.visit(visitor)
    except TransformError as e:
        print(f"{filename} failed transform: {e!s}")
        return

    if not visited_tree.deep_equals(source_tree):
        with open(filename, "w") as python_file:
            python_file.write(visited_tree.code)


def collect_files(base: str, exclude: list[str] | None = None) -> list[str]:
    """Collect all python files under a base directory."""
    exclude = exclude or []

    def is_python_file(path: str) -> bool:
        return bool(os.path.isfile(path) and re.search(r"\.pyi?$", path))

    def is_excluded(path: str) -> bool:
        """Check if path matches any exclude pattern."""
        normalized_path = os.path.normpath(path)
        for pattern in exclude:
            normalized_pattern = os.path.normpath(pattern)
            # Check if the path starts with the exclude pattern (for recursive exclusion)
            if normalized_path.startswith(normalized_pattern):
                return True
            # Also check if any parent directory matches
            if normalized_pattern in normalized_path.split(os.sep):
                return True
        return False

    if is_python_file(base):
        return [base]

    if os.path.isdir(base):
        python_files: list[str] = []
        for root, dirs, filenames in os.walk(base, topdown=True):
            # Filter out excluded directories (modifies in-place to prevent os.walk from descending)
            # https://docs.python.org/3/library/os.html#os.walk
            dirs[:] = [d for d in dirs if not is_excluded(os.path.join(root, d))]
            full_filenames = (f"{root}/{filename}" for filename in filenames)
            python_files.extend(
                [
                    full_filename
                    for full_filename in full_filenames
                    if is_python_file(full_filename) and not is_excluded(full_filename)
                ]
            )
        return python_files

    return []


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Codemod")
    parser.add_argument(
        "paths",
        type=str,
        nargs="+",
        help="Files and directories (recursive) including python files to be modified.",
    )
    parser.add_argument(
        "--exclude",
        type=str,
        action="append",
        default=[],
        help="Directories to exclude recursively. Can be specified multiple times.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    python_files: list[str] = []
    for path in args.paths:
        python_files += collect_files(path, exclude=args.exclude)

    for python_file in python_files:
        transform_file(SQLAlchemyV2SyntaxTransformer(), python_file)


if __name__ == "__main__":
    main()
