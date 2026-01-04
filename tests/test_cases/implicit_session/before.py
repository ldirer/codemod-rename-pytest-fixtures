# flake8: noqa
# isort: skip_file
from sqlalchemy import select

User = object()


def get_by_id(db, id: str):
    query = db.query(User)
    return query.filter_by(id=id).first()
