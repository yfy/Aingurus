"""AINGurus Enums"""
from enum import Enum


class Platform(str, Enum):
    ANDROID = "android"
    IOS = "ios"


class Source(str, Enum):
    FIREBASE = "firebase"
    INSTANA = "instana"
    DATAROID = "dataroid"
    LOGS = "logs"


class MetricType(str, Enum):
    PERFORMANCE = "performance"
    ERROR = "error"
    BEHAVIORAL = "behavioral"


class Decision(str, Enum):
    CONTINUE = "CONTINUE"
    PAUSE = "PAUSE"
    STOP = "STOP"


class Severity(str, Enum):
    NORMAL = "normal"
    WARNING = "warning"
    CRITICAL = "critical"
