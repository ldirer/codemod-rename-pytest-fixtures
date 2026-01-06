"""fixture with test_ prefix inside test class"""
# flake8: noqa
# isort: skip_file
import pytest


class TestUserManagement:
    @pytest.fixture
    def user_fixture(self):
        return {"name": "test"}

    def test_get_user(self, user_fixture):
        assert user_fixture["name"] == "test"
