# flake8: noqa
# isort: skip_file
from app.models import Person
from sqlalchemy import select


def test_some_query(db):
    print("a line before the relevant call")

    person = db.execute(select(Person).where(Person.id == "PE0000")).scalar_one()

    print("a line after the relevant call")
