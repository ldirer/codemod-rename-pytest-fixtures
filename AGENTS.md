Use `uv run pytest` to run tests.

Keep the happy path left aligned: treat edge cases first with early returns.
Don't ignore errors or silence them. It's fine to log an error for known cases that we want to be warned about.
It's also fine to let the code fail if it's not an expected case.
