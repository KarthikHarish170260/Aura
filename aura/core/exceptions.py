"""Custom exception hierarchy for the Aura application.

All Aura-specific exceptions inherit from :class:`AuraError`, making it easy
to catch any application-level error with a single ``except AuraError`` clause
while still allowing callers to handle specific failure modes individually.
"""


class AuraError(Exception):
    """Base exception for all Aura application errors.

    Attributes:
        message: Human-readable description of the error.
    """

    def __init__(self, message: str = "An Aura error occurred") -> None:
        self.message = message
        super().__init__(self.message)


class ConfigError(AuraError):
    """Raised when configuration validation or loading fails.

    Examples include missing required keys, out-of-range values, or
    malformed JSON in the config file.
    """

    def __init__(self, message: str = "Configuration error") -> None:
        super().__init__(message)


class CameraError(AuraError):
    """Raised when webcam access or frame capture fails.

    This covers situations such as the camera being unavailable, in use
    by another application, or returning corrupt frames.
    """

    def __init__(self, message: str = "Camera error") -> None:
        super().__init__(message)


class VoiceError(AuraError):
    """Raised when voice recognition or text-to-speech operations fail.

    This includes microphone access issues, model loading failures, and
    speech synthesis errors.
    """

    def __init__(self, message: str = "Voice processing error") -> None:
        super().__init__(message)


class DatabaseError(AuraError):
    """Raised when database operations fail.

    Covers SQLite connection issues, query failures, schema migration
    problems, and data integrity violations.
    """

    def __init__(self, message: str = "Database error") -> None:
        super().__init__(message)


class CalibrationError(AuraError):
    """Raised when posture calibration fails or produces invalid results.

    This can happen when the user is not properly visible to the camera,
    landmark detection fails, or computed baseline angles are outside
    acceptable ranges.
    """

    def __init__(self, message: str = "Posture calibration error") -> None:
        super().__init__(message)
