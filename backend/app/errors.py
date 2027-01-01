class ApiError(Exception):
    """Shown to the person as plain English. `extra` carries data the page needs, such as a new quote."""

    def __init__(self, status: int, code: str, message: str, /, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra


def not_found(what: str = "That page") -> ApiError:
    return ApiError(404, "not_found", f"{what} was not found.")
