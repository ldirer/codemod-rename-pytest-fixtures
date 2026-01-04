# flake8: noqa
# isort: skip_file
import os

router = UserResponse = object()


@router.delete("/users/{user_id}", response_model=UserResponse)
def some_endpoint():
    ...
