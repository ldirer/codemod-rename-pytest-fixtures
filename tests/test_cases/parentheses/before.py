# flake8: noqa
# isort: skip_file
# import to workaround a glitch in current 'add imports' code, crashing when there are no existing imports
import os

db = User = object()
account_id = some_id = 1
select = lambda x: x
User = object()

user = db.query(User).filter_by(account_id=account_id, some_id=some_id).first()
