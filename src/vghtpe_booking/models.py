"""Domain models and result types for VGHTPE auto-booking."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from types import TracebackType

from vghtpe_booking.security import SecretRegistry, SecretValue


class ValidationError(ValueError):
    """Raised when user-supplied input fails domain validation."""


class SessionPeriod(StrEnum):
    """VGHTPE clinic session period."""

    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"
    ANY = "ANY"

    @property
    def label_zh(self) -> str:
        labels = {
            SessionPeriod.MORNING: "上午診",
            SessionPeriod.AFTERNOON: "下午診",
            SessionPeriod.EVENING: "夜診",
            SessionPeriod.ANY: "不限午別",
        }
        return labels[self]


class FailureReason(StrEnum):
    """Categorized booking or cancellation failure reason.

    Includes M1 compatibility aliases (FULL_CLOSED/CANCELLED_CLINIC, CAPTCHA_ERROR,
    INVALID_CREDENTIALS, UNKNOWN) alongside canonical M2 parser classifications.
    """

    FULL = "FULL"
    FULL_CLOSED = "FULL_CLOSED"  # M1 alias; M2 parser emits CLOSED_OR_LEAVE
    CANCELLED_CLINIC = "CANCELLED_CLINIC"  # M1 alias; M2 parser emits CLOSED_OR_LEAVE
    CLOSED_OR_LEAVE = "CLOSED_OR_LEAVE"
    PAST_CUTOFF = "PAST_CUTOFF"
    CAPTCHA_ERROR = "CAPTCHA_ERROR"  # M1 alias; M2 parser emits CAPTCHA_INVALID
    CAPTCHA_INVALID = "CAPTCHA_INVALID"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"  # M1 alias; M2 emits PATIENT_NOT_FOUND
    PATIENT_NOT_FOUND = "PATIENT_NOT_FOUND"
    DUPLICATE_BOOKING = "DUPLICATE_BOOKING"
    SLOT_NOT_FOUND = "SLOT_NOT_FOUND"
    SUSPENDED = "SUSPENDED"
    RATE_LIMITED = "RATE_LIMITED"
    TIMEOUT = "TIMEOUT"
    USER_ABORTED = "USER_ABORTED"
    UNKNOWN = "UNKNOWN"  # M1 alias; M2 parser emits UNKNOWN_ERROR
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


class BirthDate:
    """Masked in-memory representation of a validated birth date."""

    def __init__(self, value: date) -> None:
        self._secret = SecretValue(f"{value.year:04d}-{value.month:02d}-{value.day:02d}")

    @property
    def is_cleared(self) -> bool:
        return self._secret.is_cleared

    def as_date(self) -> date:
        raw = self._secret.reveal()
        year_s, month_s, day_s = raw.split("-")
        return date(int(year_s), int(month_s), int(day_s))

    @property
    def pbirth_mm(self) -> str:
        return f"{self.as_date().month:02d}"

    @property
    def pbirth_dd(self) -> str:
        return f"{self.as_date().day:02d}"

    def to_gregorian_str(self, sep: str = "-") -> str:
        d = self.as_date()
        return f"{d.year:04d}{sep}{d.month:02d}{sep}{d.day:02d}"

    def to_roc_str(self, sep: str = "-") -> str:
        """Format as ROC date string (YYY-MM-DD). Pre-1912 dates have no ROC year and raise."""
        d = self.as_date()
        roc_year = d.year - 1911
        if roc_year < 1:
            raise ValidationError("民國年份必須大於或等於 1（不支援 1912 年前之民國紀年轉換）。")
        return f"{roc_year:03d}{sep}{d.month:02d}{sep}{d.day:02d}"

    def sensitive_representations(self) -> list[str]:
        """Return Gregorian and ROC formatting variants (padded/unpadded) for log redaction."""
        if self.is_cleared:
            return []
        d = self.as_date()
        year_variants = [f"{d.year:04d}"]
        roc_year = d.year - 1911
        if roc_year >= 1:
            year_variants.append(f"{roc_year:03d}")
            if str(roc_year) != f"{roc_year:03d}":
                year_variants.append(str(roc_year))

        month_variants = list(dict.fromkeys([f"{d.month:02d}", str(d.month)]))
        day_variants = list(dict.fromkeys([f"{d.day:02d}", str(d.day)]))

        variants: set[str] = {f"{y}{d.month:02d}{d.day:02d}" for y in year_variants}
        for y in year_variants:
            for m in month_variants:
                for day in day_variants:
                    variants.add(f"{y}-{m}-{day}")
                    variants.add(f"{y}/{m}/{day}")

        return sorted(variants, key=len, reverse=True)

    def clear(self) -> None:
        self._secret.clear()

    def __repr__(self) -> str:
        return "BirthDate('***')"

    def __str__(self) -> str:
        return "***"


@dataclass
class PatientCredentials:
    """In-memory sensitive patient credentials with explicit wipe support."""

    national_id: SecretValue
    birth_date: BirthDate
    web_password: SecretValue | None = None

    @property
    def is_cleared(self) -> bool:
        pwd_cleared = self.web_password is None or self.web_password.is_cleared
        return self.national_id.is_cleared and self.birth_date.is_cleared and pwd_cleared

    def collect_secrets(self) -> list[str]:
        """Extract active sensitive strings from memory for log/detail redaction."""
        secrets: list[str] = []
        if not self.national_id.is_cleared:
            secrets.append(self.national_id.reveal())
        secrets.extend(self.birth_date.sensitive_representations())
        if self.web_password is not None and not self.web_password.is_cleared:
            secrets.append(self.web_password.reveal())
        return secrets

    def register_secrets(self, registry: SecretRegistry) -> None:
        """Register all sensitive string variants into a log redaction registry."""
        for secret in self.collect_secrets():
            registry.register(secret)

    def clear(self) -> None:
        self.national_id.clear()
        self.birth_date.clear()
        if self.web_password is not None:
            self.web_password.clear()

    def __repr__(self) -> str:
        has_pwd = self.web_password is not None
        return (
            "PatientCredentials("
            f"national_id='***', birth_date='***', has_web_password={has_pwd})"
        )

    def __str__(self) -> str:
        return self.__repr__()

    def __enter__(self) -> PatientCredentials:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.clear()


@dataclass
class BookingRequest:
    """Complete return-visit booking request containing credentials and target slot."""

    credentials: PatientCredentials
    department: str
    visit_date: date
    doctor_name: str
    session: SessionPeriod = SessionPeriod.ANY

    def collect_secrets(self) -> list[str]:
        """Extract active sensitive strings from credentials for redaction."""
        return self.credentials.collect_secrets()

    def register_secrets(self, registry: SecretRegistry) -> None:
        self.credentials.register_secrets(registry)

    def clear(self) -> None:
        self.credentials.clear()

    def __repr__(self) -> str:
        return (
            "BookingRequest("
            f"department={self.department!r}, "
            f"visit_date={self.visit_date.isoformat()!r}, "
            f"doctor_name={self.doctor_name!r}, "
            f"session={self.session.value!r}, "
            "credentials=***)"
        )

    def __str__(self) -> str:
        return self.__repr__()

    def __enter__(self) -> BookingRequest:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.clear()


@dataclass(frozen=True)
class ResultRecord:
    """Single parsed row from a VGHTPE booking or cancellation result table."""

    visit_date: date | None = None
    weekday: str | None = None
    department: str | None = None
    session: SessionPeriod | None = None
    room_number: str | None = None
    doctor_name: str | None = None
    queue_number: str | None = None
    location: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class BookingResult:
    """Structured result of an outpatient booking attempt."""

    success: bool
    queue_number: str | None = None
    room_number: str | None = None
    visit_date: date | None = None
    session: SessionPeriod | None = None
    doctor_name: str | None = None
    department: str | None = None
    failure_reason: FailureReason | None = None
    detail: str = ""
    location: str | None = None
    status_code: str | None = None
    records: tuple[ResultRecord, ...] = ()


@dataclass(frozen=True)
class CancelResult:
    """Structured result of a booking cancellation attempt."""

    success: bool
    detail: str = ""
    failure_reason: FailureReason | None = None
    visit_date: date | None = None
    session: SessionPeriod | None = None
    department: str | None = None
    doctor_name: str | None = None
    room_number: str | None = None
    queue_number: str | None = None
    location: str | None = None
    status_code: str | None = None
    records: tuple[ResultRecord, ...] = ()
