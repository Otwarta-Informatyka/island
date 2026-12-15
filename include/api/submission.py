from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

ExecutionMode = Literal[2, 3]
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def _parse_int(value: object, field: str) -> int:
    if type(value) is int:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    raise ValueError(f"Invalid {field}: expected an integer")


@dataclass(slots=True)
class Submission:
    session_id: int
    user_id: str
    problem_id: int
    execution_mode: ExecutionMode
    exposed_port: int
    exposure_time: int  # minutes
    listenerUrl: str
    submission_time: datetime

    @classmethod
    def from_dict(cls, data: dict) -> "Submission":
        if not isinstance(data, dict):
            raise ValueError("Submission must be a JSON object")

        try:
            return cls(
                session_id=_parse_int(data["session_id"], "session_id"),
                user_id=data["user_id"],
                problem_id=_parse_int(data["problem_id"], "problem_id"),
                execution_mode=_parse_int(data["execution_mode"], "execution_mode"),
                exposed_port=_parse_int(data["exposed_port"], "exposed_port"),
                exposure_time=_parse_int(data["exposure_time"], "exposure_time"),
                listenerUrl=data["listenerUrl"],
                submission_time=datetime.strptime(
                    data["submission_time"], DATETIME_FORMAT
                ),
            )
        except KeyError as exc:
            raise ValueError(f"Missing submission field: {exc.args[0]}") from exc
        except TypeError as exc:
            raise ValueError("Invalid submission field type") from exc

    def to_dict(self) -> dict:
        data = asdict(self)
        data["submission_time"] = self.submission_time.strftime(DATETIME_FORMAT)
        return data

    def __post_init__(self):
        for field in ("session_id", "problem_id", "execution_mode",
                      "exposed_port", "exposure_time"):
            if type(getattr(self, field)) is not int:
                raise ValueError(f"Invalid {field}: expected an integer")

        if self.session_id <= 0 or self.problem_id <= 0:
            raise ValueError("session_id and problem_id must be positive")

        if not isinstance(self.user_id, str) or not self.user_id.strip():
            raise ValueError("Invalid user_id")

        if self.execution_mode not in (2, 3):
            raise ValueError("Unsupported CTF execution mode")

        if not 1 <= self.exposed_port <= 65535:
            raise ValueError("Invalid exposed_port")

        if self.execution_mode == 3 and self.exposed_port != 80:
            raise ValueError("Static CTF challenges must use port 80")

        if not 2 <= self.exposure_time <= 60:
            raise ValueError("exposure_time must be between 2 and 60 minutes")

        if not isinstance(self.listenerUrl, str) or any(
            char.isspace() for char in self.listenerUrl
        ):
            raise ValueError("Invalid listenerUrl")
        url = urlsplit(self.listenerUrl)
        if (url.scheme not in ("http", "https") or not url.hostname
                or url.username is not None or url.password is not None
                or url.query or url.fragment):
            raise ValueError("Invalid listenerUrl")
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError("Invalid listenerUrl port")

        if not isinstance(self.submission_time, datetime):
            raise ValueError("Invalid submission_time")
        if self.submission_time.tzinfo is not None:
            raise ValueError("submission_time must use the ESIT local time format")

    @property
    def sandbox_name(self) -> str:
        return f"esit-sandbox-{self.session_id}"

    @property
    def exposure_seconds(self) -> int:
        return self.exposure_time * 60
