class UserFacingError(Exception):
    """Error shown to the user in three parts. what/tried/todo are text-catalog keys."""

    def __init__(self, what: str, tried: str, todo: str, details: str = "") -> None:
        super().__init__(what)
        self.what, self.tried, self.todo, self.details = what, tried, todo, details
