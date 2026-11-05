"""Inclusive calendar bounds with explicit uncertainty; no capture-time inference."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class DateValue:
    earliest: date | None
    latest: date | None
    precision: str
    original_text: str = ""
    basis_citation_id: str | None = None

    def __post_init__(self) -> None:
        if self.precision not in {"day", "month", "year", "range", "unknown"}:
            raise ValueError("Unknown date precision")
        if self.precision == "unknown":
            if self.earliest is not None or self.latest is not None:
                raise ValueError("Unknown dates require null bounds")
            return
        start, end = self.earliest, self.latest
        if start is None or end is None or start > end:
            raise ValueError("Known date bounds must be ordered and complete")
        if self.precision == "day" and start != end:
            raise ValueError("Day precision requires equal bounds")
        if self.precision == "month" and (start.day != 1 or end != date(start.year, start.month, monthrange(start.year, start.month)[1])):
            raise ValueError("Month precision requires one complete calendar month")
        if self.precision == "year" and (start != date(start.year, 1, 1) or end != date(start.year, 12, 31)):
            raise ValueError("Year precision requires one complete calendar year")

    @classmethod
    def parse(cls, data: Any) -> "DateValue":
        if not isinstance(data, dict) or not {"earliest", "latest", "precision"}.issubset(data):
            raise ValueError("DateValue requires bounds and precision")
        def bound(key: str) -> date | None:
            value = data[key]
            if value is None:
                return None
            if not isinstance(value, str) or len(value) != 10:
                raise ValueError("Date bounds must be ISO calendar dates, not timestamps")
            parsed = date.fromisoformat(value)
            if parsed.isoformat() != value:
                raise ValueError("Date bounds must use YYYY-MM-DD calendar dates")
            return parsed
        if not isinstance(data["precision"], str) or not isinstance(data.get("original_text", ""), str):
            raise ValueError("Date precision and original text must be strings")
        basis = data.get("basis_citation_id")
        if basis is not None and not isinstance(basis, str):
            raise ValueError("Date citation must be an ID or null")
        return cls(bound("earliest"), bound("latest"), data["precision"], data.get("original_text", ""), basis)

    def as_dict(self) -> dict[str, Any]:
        return {"earliest": self.earliest.isoformat() if self.earliest else None,
                "latest": self.latest.isoformat() if self.latest else None,
                "precision": self.precision, "original_text": self.original_text,
                "basis_citation_id": self.basis_citation_id}

    @property
    def label(self) -> str:
        if self.precision == "unknown":
            return "Undated"
        if self.original_text:
            return self.original_text
        if self.earliest is None or self.latest is None:
            raise ValueError("Missing bounds")
        if self.precision == "month":
            return self.earliest.strftime("%Y-%m")
        if self.precision == "year":
            return str(self.earliest.year)
        if self.earliest == self.latest:
            return self.earliest.isoformat()
        return f"{self.earliest.isoformat()} – {self.latest.isoformat()}"


@dataclass(frozen=True)
class TemporalValue:
    kind: str
    event: DateValue | None = None
    start: DateValue | None = None
    end: DateValue | None = None
    as_of: DateValue | None = None
    end_state: str | None = None
    explanation: str = ""

    @classmethod
    def parse(cls, data: Any) -> "TemporalValue":
        if not isinstance(data, dict) or data.get("kind") not in {"event", "interval", "snapshot", "unknown"}:
            raise ValueError("Invalid temporal kind")
        if data.get("as_of_date") is not None and data.get("observed_as_of") is not None:
            raise ValueError("Supply one as-of date field")
        if (data.get("as_of_date") is not None and data["kind"] != "snapshot"
                or data.get("observed_as_of") is not None and data["kind"] != "interval"):
            raise ValueError("As-of date field must match the temporal kind")
        def read(key: str) -> DateValue | None:
            return DateValue.parse(data[key]) if data.get(key) is not None else None
        result = cls(data["kind"], read("event_date"), read("start_date"), read("end_date"),
                     read("as_of_date") or read("observed_as_of"), data.get("end_state"), data.get("explanation", ""))
        result.validate()
        return result

    def validate(self) -> None:
        if self.kind == "unknown":
            if any((self.event, self.start, self.end, self.as_of, self.end_state)) or not isinstance(self.explanation, str) or not self.explanation.strip():
                raise ValueError("Undated assertions require an explanation and no invented dates")
        elif self.kind == "event":
            if self.event is None or self.event.precision == "unknown" or any((self.start, self.end, self.as_of, self.end_state)):
                raise ValueError("Event requires only a supported event date")
        elif self.kind == "snapshot":
            if self.as_of is None or self.as_of.precision == "unknown" or any((self.start, self.end, self.event, self.end_state)):
                raise ValueError("Snapshot requires only a supported as-of date")
        elif self.kind == "interval":
            if self.start is None or self.start.precision == "unknown" or self.event is not None:
                raise ValueError("Interval requires a supported start")
            if self.end_state == "known":
                if self.end is None or self.end.precision == "unknown" or self.as_of is not None:
                    raise ValueError("Known end requires only an end date")
                if self.start.earliest is not None and self.end.latest is not None and self.end.latest < self.start.earliest:
                    raise ValueError("Interval ends before it begins")
            elif self.end_state == "ongoing_as_of":
                if self.as_of is None or self.as_of.precision == "unknown" or self.end is not None:
                    raise ValueError("Ongoing interval requires observed-as-of, not an invented end")
                if self.start.earliest is not None and self.as_of.latest is not None and self.as_of.latest < self.start.earliest:
                    raise ValueError("As-of predates interval start")
            elif self.end_state == "unknown":
                if self.end is not None or self.as_of is not None:
                    raise ValueError("Unknown end supports only the documented start")
            else:
                raise ValueError("Explicit interval end state required")
        else:
            raise ValueError("Unknown temporal kind")

    def bounds(self, definite: bool = False) -> tuple[date, date] | None:
        self.validate()
        if self.kind == "unknown":
            return None
        point = self.event if self.kind == "event" else self.as_of if self.kind == "snapshot" else self.start
        if point is None or point.earliest is None or point.latest is None:
            return None
        if self.kind != "interval" or self.end_state == "unknown":
            return point.earliest, point.latest
        stop = self.end if self.end_state == "known" else self.as_of
        if stop is None or stop.earliest is None or stop.latest is None:
            return None
        start, end = (point.latest, stop.earliest) if definite else (point.earliest, stop.latest)
        return (start, end) if start <= end else None

    def matches(self, start: date | None, end: date | None, include_undated: bool = False, definite: bool = False) -> bool:
        if start is not None and end is not None and start > end:
            raise ValueError("Filter start is after end")
        if start is None and end is None:
            return True
        possible = self.bounds()
        if possible is None:
            return include_undated
        lower, upper = start or date.min, end or date.max
        if definite and (self.kind != "interval" or self.end_state == "unknown"):
            return lower <= possible[0] and possible[1] <= upper
        bounds = self.bounds(definite)
        return bounds is not None and bounds[0] <= upper and bounds[1] >= lower

    @property
    def label(self) -> str:
        if self.kind == "unknown":
            return "Undated"
        if self.kind == "event" and self.event:
            return self.event.label
        if self.kind == "snapshot" and self.as_of:
            return f"As of {self.as_of.label}"
        if self.start:
            stop = self.end.label if self.end else f"ongoing as of {self.as_of.label}" if self.as_of else "end unknown"
            return f"{self.start.label} – {stop}"
        raise ValueError("Invalid temporal data")
