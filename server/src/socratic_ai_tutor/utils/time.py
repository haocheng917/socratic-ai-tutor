from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")

def get_next_reset_time(now: datetime) -> datetime:
    return (now.astimezone(SHANGHAI) + timedelta(days=1)).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    ).astimezone(timezone.utc)


HOLIDAYS = {
    # 元旦
    date(2027, 1, 1),

    # 春节
    *{date(2027, 2, day) for day in range(5, 14)},

    # 清明节
    *{date(2027, 4, day) for day in range(3, 6)},

    # 劳动节
    *{date(2027, 5, day) for day in range(1, 6)},

    # 端午节
    date(2027, 6, 9),

    # 中秋节
    date(2027, 9, 15),

    # 国庆节
    *{date(2027, 10, day) for day in range(1, 8)},
}

def is_peak_time() -> bool:
    now = datetime.now(SHANGHAI)

    if now.weekday() >= 5 or now.date() in HOLIDAYS:
        return False

    current_time = now.time()

    return (
        time(9) <= current_time < time(12)
        or time(14) <= current_time < time(18)
    )
