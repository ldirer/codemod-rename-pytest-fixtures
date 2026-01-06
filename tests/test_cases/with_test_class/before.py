"""fixture with test_ prefix inside test class"""
# flake8: noqa
# isort: skip_file
import pytest


class TestUserManagement:
    @pytest.fixture
    def test_user(self):
        return {"name": "test"}

    def test_get_user(self, test_user):
        assert test_user["name"] == "test"
