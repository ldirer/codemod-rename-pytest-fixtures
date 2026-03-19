"""local variable with same name as fixture should not be renamed"""
# flake8: noqa
# isort: skip_file
import pytest


@pytest.fixture
def user_fixture():
    return {"name": "test"}


def test_function(user_fixture):
    assert user_fixture["name"] == "test"


def test_another_function():
    test_user = {"name": "local"}
    assert test_user["name"] == "local"
