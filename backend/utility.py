from datetime import datetime

# validates strings with a format of "%Y-%m-%dT%H:%M" eg. "2026-11-11T18:00"
def validate_datetime(value: str) -> bool:
    
    datetime.strptime(value, "%Y-%m-%dT%H:%M")

    return value