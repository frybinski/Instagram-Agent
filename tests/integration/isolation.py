"""R4 helper: every route that shows workspace data is listed here by later packages.
The test in test_auth.py visits each one as a user of workspace A and expects nothing of B."""

WORKSPACE_ROUTES: list[str] = ["/", "/team", "/media", "/settings"]
