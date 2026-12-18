from datetime import datetime, time
from zoneinfo import ZoneInfo


def birthday_unlock_datetime(settings):
    if isinstance(settings.unlock_time, str):
        hour, minute = map(int, settings.unlock_time.split(':')[:2])
        unlock_time = time(hour, minute)
    else:
        unlock_time = settings.unlock_time

    timezone = ZoneInfo(settings.timezone or 'Africa/Lagos')
    local = datetime.combine(settings.birthday_date, unlock_time, tzinfo=timezone)
    return local


def is_birthday_unlocked(settings):
    timezone = ZoneInfo(settings.timezone or 'Africa/Lagos')
    now = datetime.now(timezone)
    return now >= birthday_unlock_datetime(settings)
