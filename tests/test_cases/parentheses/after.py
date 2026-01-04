# flake8: noqa
# isort: skip_file
# import to workaround a glitch in current 'add imports' code, crashing when there are no existing imports
import os
from sqlalchemy import select

db = User = object()
account_id = some_id = 1
select = lambda x: x
User = object()

user = db.scalars(select(User).filter_by(account_id=account_id, some_id=some_id)).first()
