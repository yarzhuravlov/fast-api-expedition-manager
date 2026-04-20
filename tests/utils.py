from datetime import datetime, timedelta


def is_within_range(
    dt_to_check: datetime,
    base_dt: datetime,
    seconds: int = 5,
) -> bool:
    diff = abs(base_dt - dt_to_check)
    return diff <= timedelta(seconds=seconds)
