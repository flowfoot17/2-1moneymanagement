"""프로그램에서 사용하는 오류."""


class AppError(Exception):
    """사용자에게 원인과 해결 힌트를 알려주는 오류."""

    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint