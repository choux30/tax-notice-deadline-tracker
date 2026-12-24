from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

ENGINE = "1.0.0"
CALENDAR = "us-dc-1"
LIMIT = (
    "Fictional notices only. No tax or legal advice. If dates differ, trust the printed date, "
    "seek qualified help and record a correction. Estimates depend on the inputs and cited rule."
)


class Problem(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        self.code, self.message, self.status = code, message, status


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


def parse_day(x):
    if type(x) is date:
        return x
    if not isinstance(x, str) or len(x) != 10 or x[4] != "-" or x[7] != "-":
        raise ValueError("Use YYYY-MM-DD")
    return date.fromisoformat(x)


Day = Annotated[date, BeforeValidator(parse_day), Field(ge=date(2022, 1, 1), le=date(2035, 12, 31))]


class Dates(Model):
    notice_type: str = Field(max_length=35)
    notice_date: Day
    received_date: Day | None = None
    mailing_date: Day | None = None
    printed_date: Day | None = None
    appointment_date: Day | None = None


class Intake(Dates):
    fictional_label: str = Field(
        pattern=r"^Fictional (Birch|Cedar|Elm|Fern|Maple|Pine|Oak|Willow) [0-9]{3}$"
    )


class Extension(Model):
    approved: Literal[True]
    additional_days: int = Field(gt=0, le=365, strict=True)


class Source(Model):
    title: str
    url: str
    accessed: date


class Rule(Model):
    notice_type: str
    aliases: list[str]
    title: str
    stage: dict[str, str]
    version: str
    window_days: int | None
    unit: str = "calendar days"
    start_date_rule: Literal["notice_date", "mailing_date", "printed_date"]
    roll_policy: Literal["next_business_day", "none"]
    extension_policy: Literal["available", "unavailable", "unknown"]
    reminder_offsets: list[int] = [14, 7, 2, 0]
    explanation: str
    citations: list[Source]
    effective_from: date
    effective_until: date | None = None
    reviewed: date
    review_by: date
    appointment: bool = False
    professional_review: bool = False
    status: str = "active"


class Step(Model):
    kind: Literal["start", "add", "roll", "printed", "final"]
    date: date
    reason: str
    text: str


class Result(Model):
    deadline_date: date
    summary: str
    trace: list[Step]
    warnings: list[str]
    template_version: str
    calendar_version: str
    engine_version: str = ENGINE
    citations: list[Source]
    stage: str
    purpose: str
    limits: str = LIMIT


class Preview(Model):
    results: list[Result]
    template: Rule
    warnings: list[str]
    limits: str = LIMIT


class Reminder(Model):
    id: int
    offset_days: int
    remind_on: date
    status: str


class Record(Result):
    id: int
    notice_id: int
    reason: str
    supersedes_computation_id: int | None
    input_snapshot: dict
    created_at: datetime
    reminders: list[Reminder]
    current: bool


class Event(Model):
    id: int
    event_type: str
    actor: str
    payload: dict
    previous_hash: str
    entry_hash: str
    created_at: datetime


class Notice(Model):
    warnings: list[str]
    id: int
    fictional_label: str
    notice_type: str
    notice_date: date
    received_date: date | None
    status: str
    supersedes_notice_id: int | None
    replaced_by: int | None
    created_at: datetime
    computations: list[Record]
    audit: list[Event]
    days_remaining: int | None
    next_date: date | None
    as_of: date
    limits: str = LIMIT


class Replay(Model):
    matches: bool
    result: Result
