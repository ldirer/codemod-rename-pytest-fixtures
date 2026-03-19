"""fixtures starting with test_ should be renamed"""
# flake8: noqa
# isort: skip_file
import pytest


def test_function(user_fixture):
    assert user_fixture["name"] == "test"


@pytest.fixture
def user_fixture():
    return {"name": "test"}
