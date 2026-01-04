import libcst
import pytest

from rename_pytest_fixtures.transformer import Transformer

from .collector import FileTestCase
from .collector import collect_test_cases


@pytest.mark.parametrize("test_case", collect_test_cases())
def test_transformer_on_test_cases(test_case: FileTestCase) -> None:
    source_tree = libcst.parse_module(test_case.before)
    # print(source_tree)
    visited_tree = source_tree.visit(Transformer())
    assert visited_tree.code == test_case.after


@pytest.mark.parametrize(
    "before, after",
    [
        pytest.param("...", "...", id="ellipsis_placeholder"),
    ],
)
def test_transformer(monkeypatch, before: str, after: str):
    source_tree = libcst.parse_module(before)
    visited_tree = source_tree.visit(Transformer())
    assert visited_tree.code == after
