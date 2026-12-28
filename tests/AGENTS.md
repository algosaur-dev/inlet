# Test rules
- Tests build `Settings` themselves and use an in-memory database; never read `.env`.
- A bug fix starts with a test that fails for the bug's reason.
