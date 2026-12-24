from datetime import date, timedelta

from app.schemas import Dates, Problem, Result, Rule, Step


def pretty(day: date) -> str:
    return f"{day:%A, %B} {day.day}, {day.year}"


def warnings_at(d: Dates, r: Rule, today: date) -> list[str]:
    notes = []
    if d.notice_date > today:
        notes.append("The notice date is in the future.")
    if today >= r.review_by:
        notes.append("This template is due for review. Verify the cited guidance.")
    return notes


def compute(
    d: Dates,
    r: Rule,
    calendar: dict[date, str],
    version: str,
    *,
    base: date | None = None,
    extra: int = 0,
) -> list[Result]:
    """Pure arithmetic. Time-dependent messages are kept outside the replayed result."""
    if d.notice_type not in [r.notice_type, *r.aliases]:
        raise Problem("wrong_rule", "The template does not match this notice.")
    if d.notice_date < r.effective_from or (
        r.effective_until and d.notice_date > r.effective_until
    ):
        raise Problem("inactive_rule", "No matching rule for this date.")
    notes = []
    if d.received_date:
        if d.received_date < d.notice_date:
            raise Problem("early_receipt", "Received date cannot precede the notice date.")
        if (d.received_date - d.notice_date).days >= 14:
            notes.append("Receipt was at least two weeks later. It does not restart the clock.")
    if d.appointment_date and not r.appointment:
        raise Problem("unexpected_appointment", "Only examination letters support appointments.")
    if d.mailing_date and r.start_date_rule != "mailing_date":
        raise Problem("unexpected_mailing", "This rule does not use a mailing date.")
    if d.mailing_date and d.received_date and d.received_date < d.mailing_date:
        raise Problem("before_mail", "Receipt cannot precede mailing.")
    if r.window_days == 0 and d.printed_date:
        raise Problem("immediate", "This immediate marker has no future payment window.")
    if r.professional_review:
        notes.append("Professional review needed. " + r.explanation)
    if r.window_days:
        notes.append("Domestic planning estimate. Check the printed date and any special rules.")
    days: int | None
    if base is not None:
        if r.extension_policy != "available" or not 1 <= extra <= 365:
            raise Problem("extension_unavailable", "This template does not support this extension.")
        start, days, field = base, extra, "prior deadline"
        notes.append(
            "Approved extra days are modeled from the prior deadline. Check the approval letter."
        )
    else:
        start, days, field = (
            getattr(d, r.start_date_rule),
            r.window_days,
            r.start_date_rule.replace("_", " "),
        )
        if not start:
            raise Problem(
                "date_required",
                f"Enter the {field} from the fictional letter. This template cannot infer it.",
            )
    purpose = r.title
    stage = r.stage.get(d.notice_type, purpose)

    def result(end, steps, kind):
        if end > date(2036, 12, 31):
            raise Problem("calendar_range", "This result exceeds the supported holiday calendar.")
        steps.append(Step(kind="final", date=end, reason=kind, text=f"Track {pretty(end)}."))
        return Result(
            deadline_date=end,
            summary=f"{kind} is tracked for {pretty(end)}.",
            trace=steps,
            warnings=notes,
            template_version=r.version,
            calendar_version=version,
            citations=r.citations,
            stage=stage,
            purpose=kind,
        )

    def initial(day, name):
        return Step(kind="start", date=day, reason=name, text=f"Use the {name} of {pretty(day)}.")

    trace = [initial(start, field)]
    end = start
    if days is not None:
        end = start + timedelta(days=days)
        trace.append(
            Step(
                kind="add",
                date=end,
                reason=str(days),
                text=f"Add {days} calendar days to reach {pretty(end)}."
                if days
                else "Immediate marker. No extra days apply.",
            )
        )
        if r.roll_policy == "next_business_day":
            while end.weekday() >= 5 or end in calendar:
                reason = end.strftime("%A") if end.weekday() >= 5 else calendar[end]
                trace.append(
                    Step(
                        kind="roll", date=end, reason=reason, text=f"Skip {pretty(end)} ({reason})."
                    )
                )
                end += timedelta(days=1)
        if not base and d.printed_date and d.printed_date != end:
            notes.append(
                "Dates differ. The earlier date is flagged for review. Trust the date printed on the real notice and seek qualified help."
            )
            trace.append(
                Step(
                    kind="printed",
                    date=d.printed_date,
                    reason="mismatch",
                    text=f"Compare {pretty(end)} with the printed date of {pretty(d.printed_date)}. Flag the earlier date.",
                )
            )
            end = min(end, d.printed_date)
    results = [result(end, trace, purpose)]
    if d.appointment_date:
        results.append(
            result(
                d.appointment_date, [initial(d.appointment_date, "appointment date")], "Appointment"
            )
        )
    return results
