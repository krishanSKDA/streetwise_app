from datetime import UTC, datetime


def iso_utc(moment: datetime) -> str:
    """The one format every timestamp is stored in: 2026-10-25T08:14:00.000Z."""
    utc = moment.astimezone(UTC)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc.microsecond // 1000:03d}Z"
