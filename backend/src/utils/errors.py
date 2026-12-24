class AppError(Exception):
    """A domain error with a stable machine-readable code. Surfaces as JSON on REST and as a tool error on MCP."""

    def __init__(self, code: str, message: str, status: int = 422, details: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details or {}

    def as_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}
