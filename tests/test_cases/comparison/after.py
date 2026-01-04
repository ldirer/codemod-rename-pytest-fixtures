# flake8: noqa
# isort: skip_file
import os
from sqlalchemy import func
from sqlalchemy import select


def test_func(db):
    assert verification_count == db.execute(select(func.count(Verification.id))).scalar_one()
