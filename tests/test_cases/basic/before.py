"""fixtures starting with test_ should be renamed"""
# flake8: noqa
# isort: skip_file
import pytest


@pytest.fixture
def test_user():
    return {"name": "test"}


def test_function(test_user):
    assert test_user["name"] == "test"
