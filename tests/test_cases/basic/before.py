# flake8: noqa
# isort: skip_file
from app.models import Person


def test_some_query(db):
    print("a line before the relevant call")

    person = db.query(Person).filter(Person.id == "PE0000").one()

    print("a line after the relevant call")
