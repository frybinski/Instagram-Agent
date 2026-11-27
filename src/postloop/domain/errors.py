class UserFacingError(Exception):
    """Error shown to the user in three parts. what/tried/todo are text-catalog keys."""

    def __init__(
        self, what: str, tried: str, todo: str, details: str = "", status: int = 400
    ) -> None:
        super().__init__(what)
        self.what, self.tried, self.todo, self.details = what, tried, todo, details
        self.status = status


class TemporaryError(UserFacingError):
    """Worth trying again later without the user doing anything (provider busy or unreachable)."""


class TokenExpiredError(Exception):
    """A stored access to an outside account no longer works: the user has to connect again."""
