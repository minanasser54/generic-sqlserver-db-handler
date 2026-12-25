class DBHandlerError(Exception):
    """Base class for this library's errors."""


class KeyValidationError(DBHandlerError, ValueError):
    """Upsert, update or delete keys are invalid."""