from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


LIVE_API_SETTINGS = (
    "FLIGHTS_API_URL", "AIRLINES_API_URL", "AIRPORT_SUGGESTIONS_API_URL", "AIRPORT_API_URL",
    "AIRLABS_API_URL", "RAPID_API_KEY", "AIRLABS_API_KEY",
)


class Settings(BaseSettings):

    # the API settings are required unless DEMO_MODE is on (checked below)
    FLIGHTS_API_URL:str = ""
    AIRLINES_API_URL:str = ""
    AIRPORT_SUGGESTIONS_API_URL:str = ""
    AIRPORT_API_URL:str = ""
    AIRLABS_API_URL:str = ""
    # one RapidAPI key covers every API the account subscribes to (AeroDataBox, Airlines by API Ninjas)
    RAPID_API_KEY:str = ""
    AIRLABS_API_KEY:str = ""
    # ALLOWED_ORIGINS: list[str] = ["http://localhost:4200"]

    # serve recorded data from backend/demo_data instead of calling the flight APIs (see services/demo.py)
    DEMO_MODE:bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

# checked here rather than in a pydantic validator: a validation error would print the settings' values, API keys included
if not settings.DEMO_MODE:
    _missing = [name for name in LIVE_API_SETTINGS if not getattr(settings, name)]
    if _missing:
        raise RuntimeError(f"Missing settings in backend/.env: {', '.join(_missing)} (or set DEMO_MODE=true)")


 # @field_validator("SECRET_KEY")
    # @classmethod
    # def require_long_secret(cls, value: str) -> str:
    #     if len(value) < 32:
    #         raise ValueError("SECRET_KEY must be at least 32 characters")
    #     return value