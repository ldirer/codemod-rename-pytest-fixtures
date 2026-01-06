"""fixtures starting with test_ should be renamed"""
# flake8: noqa
# isort: skip_file
import pytest


@pytest.fixture
def user_fixture():
    return {"name": "test"}


def test_function(user_fixture):
    assert user_fixture["name"] == "test"
