# flake8: noqa
# isort: skip_file
import os


def test_func(db):
    assert verification_count == db.query(Verification).count()
