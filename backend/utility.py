from datetime import datetime

# validates strings with a format of "%Y-%m-%dT%H:%M" eg. "2026-11-11T18:00"
def validate_datetime(value: str) -> str:
    
    datetime.strptime(value, "%Y-%m-%dT%H:%M")

    return value


def isValidICAO(icao: str) -> bool:
    """
    Validates if the given string is a valid ICAO code.
    An ICAO code is a four-letter alphanumeric code that designates each airport around the world.
    """
    return len(icao) == 4 and icao.isalnum() and icao.isupper()





def isBefore(start: str, end: str) -> bool:
    """
    Validates if the start time is before the end time.
    Both start and end should be in the format "%Y-%m-%dT%H:%M".
    """
    start_dt = datetime.strptime(start, "%Y-%m-%dT%H:%M")
    end_dt = datetime.strptime(end, "%Y-%m-%dT%H:%M")
    return start_dt < end_dt

def getTimeRangeInHours(start: str, end: str) -> float:
    """
    Returns the time range in hours between the start and end times.
    Both start and end should be in the format "%Y-%m-%dT%H:%M".
    """
    start_dt = datetime.strptime(start, "%Y-%m-%dT%H:%M")
    end_dt = datetime.strptime(end, "%Y-%m-%dT%H:%M")
    delta = end_dt - start_dt
    return delta.total_seconds() / 3600