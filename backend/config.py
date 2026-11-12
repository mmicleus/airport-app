from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    FLIGHTS_API_URL:str
    AIRLINES_API_URL:str
    AIRPORT_SUGGESTIONS_API_URL:str
    AIRPORT_API_URL:str
    AIRLABS_API_URL:str
    RAPID_API_KEY1:str
    RAPID_API_KEY2:str
    AIRLABS_API_KEY:str

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

   
settings = Settings()


 # @field_validator("SECRET_KEY")
    # @classmethod
    # def require_long_secret(cls, value: str) -> str:
    #     if len(value) < 32:
    #         raise ValueError("SECRET_KEY must be at least 32 characters")
    #     return value