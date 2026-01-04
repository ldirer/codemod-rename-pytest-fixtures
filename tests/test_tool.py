from pathlib import Path

from rename_pytest_fixtures.tool import collect_files


def test_collect_files_baseline(tmp_path):
    """Test baseline: finds all Python files including .pyi stubs."""
    (tmp_path / "module1.py").write_text("# module1")
    (tmp_path / "module2.pyi").write_text("# stub")
    (tmp_path / "subdir").mkdir()
    (tmp_path / "subdir" / "module3.py").write_text("# module3")

    files = collect_files(str(tmp_path))
    file_names = {Path(f).name for f in files}

    assert len(files) == 3  # noqa: PLR2004
    assert file_names == {"module1.py", "module2.pyi", "module3.py"}


def test_exclude_directories(tmp_path):
    """Test excluding single and multiple directories."""
    (tmp_path / "module1.py").write_text("# module1")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_module.py").write_text("# test")
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "output.py").write_text("# build")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "module2.py").write_text("# module2")

    # Single exclusion
    files = collect_files(str(tmp_path), exclude=[str(tmp_path / "tests")])
    assert len(files) == 3  # noqa: PLR2004

    # Multiple exclusions
    files = collect_files(str(tmp_path), exclude=[str(tmp_path / "tests"), str(tmp_path / "build")])
    file_names = {Path(f).name for f in files}
    assert file_names == {"module1.py", "module2.py"}


def test_exclude_recursive(tmp_path):
    """Test that exclusion works recursively on nested directories."""
    (tmp_path / "keep.py").write_text("# keep")
    (tmp_path / "exclude_dir").mkdir()
    (tmp_path / "exclude_dir" / "level1.py").write_text("# level1")
    (tmp_path / "exclude_dir" / "nested").mkdir()
    (tmp_path / "exclude_dir" / "nested" / "level2.py").write_text("# level2")
    (tmp_path / "exclude_dir" / "nested" / "deep").mkdir()
    (tmp_path / "exclude_dir" / "nested" / "deep" / "level3.py").write_text("# level3")

    files = collect_files(str(tmp_path), exclude=[str(tmp_path / "exclude_dir")])

    assert len(files) == 1
    assert Path(files[0]).name == "keep.py"


def test_exclude_by_directory_name(tmp_path):
    """Test excluding all directories matching a name (e.g., node_modules)."""
    (tmp_path / "keep.py").write_text("# keep")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "lib.py").write_text("# lib")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("# code")
    (tmp_path / "src" / "node_modules").mkdir()
    (tmp_path / "src" / "node_modules" / "lib2.py").write_text("# lib2")

    files = collect_files(str(tmp_path), exclude=["node_modules"])
    file_names = {Path(f).name for f in files}

    assert file_names == {"keep.py", "code.py"}


def test_exclude_files(tmp_path):
    """Test excluding specific files by path."""
    (tmp_path / "keep.py").write_text("# keep")
    (tmp_path / "exclude.py").write_text("# exclude")
    (tmp_path / "subdir").mkdir()
    (tmp_path / "subdir" / "keep2.py").write_text("# keep2")
    (tmp_path / "subdir" / "exclude2.py").write_text("# exclude2")

    files = collect_files(
        str(tmp_path), exclude=[str(tmp_path / "exclude.py"), str(tmp_path / "subdir" / "exclude2.py")]
    )
    file_names = {Path(f).name for f in files}

    assert file_names == {"keep.py", "keep2.py"}
