import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import ClassVar

PBKDF2_ITERATIONS = 200_000
SESSION_TIMEOUT_SEC = 900
EMAIL_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,63}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def _now() -> datetime:
    return datetime.now(UTC)


class User:
    def __init__(self, username: str, email: str, role: str, password: str) -> None:
        self.username = username
        self.email = email  # goes through the validating setter
        self.role = role
        self.active = True
        self.__password_hash = b""
        self.__password_salt = b""
        self.set_password(password)

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if not EMAIL_RE.fullmatch(value):
            raise ValueError(f"invalid email: {value!r}")
        self._email = value

    def __hash_password(self, password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)

    def set_password(self, password: str) -> None:
        self.__password_salt = os.urandom(16)
        self.__password_hash = self.__hash_password(password, self.__password_salt)

    def check_password(self, password: str) -> bool:
        actual = self.__hash_password(password, self.__password_salt)
        return hmac.compare_digest(actual, self.__password_hash)

    def deactivate(self) -> None:
        self.active = False

    def __str__(self) -> str:
        state = "active" if self.active else "inactive"
        return f"User({self.username}, {self.email}, role={self.role}, {state})"


class Admin(User):
    def __init__(
        self,
        username: str,
        email: str,
        password: str,
        permissions: set[str] | None = None,
    ) -> None:
        super().__init__(username, email, "admin", password)
        self.permissions = set(permissions or ())

    def grant_permission(self, permission: str) -> None:
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self) -> str:
        return f"{super().__str__()} permissions={sorted(self.permissions)}"


class Session:
    def __init__(self, ip: str) -> None:
        self.ip = ip
        self.login_time = self.last_activity = _now()

    def touch(self) -> None:
        self.last_activity = _now()

    def is_active(self, timeout_sec: int) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        return _now() - self.last_activity <= timedelta(seconds=timeout_sec)


@dataclass(frozen=True)
class LogEntry:
    time: datetime
    username: str
    action: str


@dataclass
class AuditLog:
    entries: list[LogEntry] = field(default_factory=list)

    def add_log(self, username: str, action: str) -> None:
        self.entries.append(LogEntry(_now(), username, action))

    def show_all(self) -> None:
        for e in self.entries:
            print(f"{e.time:%Y-%m-%d %H:%M:%S} UTC | {e.username:<8} | {e.action}")


class UserAccount:
    _ALLOWED: ClassVar[dict] = {
        "user": User,
        "session": (Session, type(None)),
        "audit": AuditLog,
    }

    def __init__(
        self,
        user: User,
        session: Session | None = None,
        audit: AuditLog | None = None,
    ) -> None:
        self._data = {"user": user, "session": session, "audit": audit or AuditLog()}

    def login(self, username: str, password: str, ip: str) -> bool:
        user: User = self["user"]
        ok = username == user.username and user.active and user.check_password(password)
        if ok:
            self["session"] = Session(ip)
            self["session"].touch()
        self["audit"].add_log(username, "login_success" if ok else "login_failure")
        return ok

    def is_authenticated(self) -> bool:
        session: Session | None = self["session"]
        return session is not None and session.is_active(SESSION_TIMEOUT_SEC)

    def logout(self) -> None:
        if self["session"] is not None:
            self["audit"].add_log(self["user"].username, "logout")
            self["session"] = None

    def __getitem__(self, key: str):
        if key not in self._ALLOWED:
            raise KeyError(key)
        return self._data[key]

    def __setitem__(self, key: str, value) -> None:
        if key not in self._ALLOWED:
            raise KeyError(key)
        if not isinstance(value, self._ALLOWED[key]):
            raise TypeError(f"wrong type for {key!r}: {type(value).__name__}")
        self._data[key] = value
