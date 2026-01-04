# flake8: noqa
# isort: skip_file
from sqlalchemy import select
from sqlalchemy import select

User = object()


def get_by_id(db, id: str):
    query = select(User)
    return db.scalars(query.filter_by(id=id)).first()
