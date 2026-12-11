import httpx
from pydantic import TypeAdapter
from config import settings
from models import AirportScheduleResponse, AirlineData,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from fastapi import HTTPException
import re

# validator for the airline lookup's JSON list; built once, reused for every call
AirlineDataResponse = TypeAdapter(list[AirlineData])


# get the departure and arrival schedule for a specific airport
async def getScheduledFlights(client:httpx.AsyncClient,icao:str, startingTime:str, endingTime:str) -> AirportScheduleResponse:
    
    # raise exception if RAPID API KEY not found
    if (not settings.RAPID_API_KEY):
      raise Exception("Configure RAPID_API_KEY to load airport schedules.")


    headers = {
        "X-RapidAPI-Key": settings.RAPID_API_KEY,
        "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"
    }

    # the request url
    url = f"{settings.FLIGHTS_API_URL}{icao}/{startingTime}/{endingTime}"

    params = {
        "withLeg": "true",
        "withCancelled": "true",
        "withCodeshared": "true",
        "withCargo": "true",
        "withPrivate": "true",
        "withLocation": "true",
    }

    try:
        result = await client.get(url,headers=headers,params=params)

        # pass the rate limit on as a 429, so the frontend can retry
        if result.status_code == 429:
            print(f"Airport schedule provider request rate limit reached, try again shortly")
            raise HTTPException(status_code=429, detail="Airport schedule provider request rate limit reached, try again shortly")

        if result.status_code == 404:
            print(f"No schedule found for airport {icao}")
            raise HTTPException(status_code=404, detail=f"No schedule found for airport {icao}")

        result.raise_for_status()
        data = result.json()
        return AirportScheduleResponse.model_validate(data)
    
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Flight data provider timed out")
    except httpx.HTTPStatusError as e:
        # path only: the AirLabs key is in the query string
        print(f"Provider error {e.response.status_code} for {e.request.url.path}: {e.response.text[:300]}")
        raise HTTPException(status_code=502, detail="Flight data provider returned an error")
    except httpx.RequestError as e:
        print(f"Could not contact the schedule provider: {e!r}")
        raise HTTPException(status_code=502, detail="Could not contact flight data provider")
    except ValueError as e:
        print(f"Unexpected provider response format: {str(e)[:500]}")
        raise HTTPException(status_code=502, detail="Unexpected provider response format, could not retrieve valid flight data")






# returns the logo url, "" if the airline has no logo, or None if the lookup failed (not cached, so it's retried)
async def get_airline_logo(client: httpx.AsyncClient, airline_name: str) -> str | None:

    if (not settings.RAPID_API_KEY):
        raise Exception("Configure RAPID_API_KEY to load airline logos.")

    headers = {
            "X-RapidAPI-Key": settings.RAPID_API_KEY,
            "X-RapidAPI-Host": "airlines-by-api-ninjas.p.rapidapi.com"
        }

    queryParams = {
        "name":airline_name
    }

    url = f"{settings.AIRLINES_API_URL}"

    try:
        response = await client.get(url, params=queryParams,headers=headers)

        # pass the rate limit on as a 429, so the frontend can retry
        if response.status_code == 429:
            print(f"Airline logo request rate limited by the provider")
            return None   # a failed lookup just means "no logo"
        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()
        # converting the raw json response to list[AirlineData]
        result = AirlineDataResponse.validate_python(response.json())
    except (httpx.HTTPError, ValueError):
        return None   # a failed lookup just means "no logo"


    return result[0].logo_url if result else ""



# will return a list of airports matching the name provided
async def get_airport_suggestions(client: httpx.AsyncClient, name: str) -> AirportSuggestionsResponse:


    if (not settings.RAPID_API_KEY):
        raise HTTPException(status_code=503,detail = "Airport suggestions are temorarily unavailable")

    headers = {
            "X-RapidAPI-Key": settings.RAPID_API_KEY,
            "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"
        }

    queryParams = {
        "q":name,
        "limit":8
    }

    url = f"{settings.AIRPORT_SUGGESTIONS_API_URL}"
       
    try:
        response = await client.get(url, params=queryParams,headers=headers)

        # pass the rate limit on as a 429, so the frontend can retry
        if response.status_code == 429:
            print(f"Airport suggestions request rate limited by the provider")
            raise HTTPException(status_code=429, detail="Airport suggestions request rate limit reached, try again shortly"
                                )    
        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()
        payload = response.json()

        # converting the json object into a AirportSuggestionsResponse(BaseModel) object
        return AirportSuggestionsResponse.model_validate(payload)

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Airport suggestions provider timed out")
    except httpx.HTTPStatusError as e:
        # path only: the AirLabs key is in the query string
        print(f"Provider error {e.response.status_code} for {e.request.url.path}: {e.response.text[:300]}")
        raise HTTPException(status_code=502, detail="Airport suggestions provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact airport suggestions provider")
    # json parsing error or Pydantic model validation error
    except ValueError as e:
        print(f"Unexpected provider response: {str(e)[:500]}")
        raise HTTPException(status_code=502, detail="Could not retrieve valid airport suggestions")
    # except Exception as e:
    #         print(repr(e))
    #         raise 



# fetches flight data including exact coordinates for the live flight tracking functionality
async def get_flight_data(client: httpx.AsyncClient, iata: str) -> AirLabsFlightResponse:

    # if API KEY not found
    if (not settings.AIRLABS_API_KEY):
        raise HTTPException(status_code=503,detail = "Live flight data is temorarily unavailable")


    queryParams = {
            "flight_iata":re.sub(r"\s+", "", iata),
            "api_key":settings.AIRLABS_API_KEY
        }

    url = f"{settings.AIRLABS_API_URL}"

       
    try:
        response = await client.get(url, params=queryParams)

        # pass the rate limit on as a 429, so the frontend can retry
        if response.status_code == 429:
            print(f"flight data request rate limited by the provider")
            raise HTTPException(status_code=429, detail="flight data request rate limit reached, try again shortly")

        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()

        payload = response.json()

        # converting the json object into a AirLabsFlightResponse(BaseModel) object
        return AirLabsFlightResponse.model_validate(payload)

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Flight data provider timed out")
    except httpx.HTTPStatusError as e:
        # path only: the AirLabs key is in the query string
        print(f"Provider error {e.response.status_code}")
        raise HTTPException(status_code=502, detail="Flight data provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact flight data provider")
    # json parsing error or Pydantic model validation error
    except ValueError as e:
        print(f"Unexpected provider response: {str(e)[:500]}")
        raise HTTPException(status_code=502, detail="Could not retrieve valid flight data")
    # except Exception as e:
    #         print(repr(e))
    #         raise 




async def get_airport_data(client: httpx.AsyncClient, icao: str) -> CompleteAirportInfo:

    # if API KEY not found
    if (not settings.RAPID_API_KEY):
        raise HTTPException(status_code=503,detail = "Airport data is temorarily unavailable")


    queryParams = {
            "withTime":"true"
        }


    headerParams = {'X-RapidAPI-Key': settings.RAPID_API_KEY,
                    'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'
                    };

    url = f"{settings.AIRPORT_API_URL}/{icao}"

       
    try:
        response = await client.get(url, params=queryParams,headers=headerParams)

        # pass the rate limit on as a 429, so the frontend can retry
        if response.status_code == 429:
            print(f"Airport data lookup for {icao} rate limited by the provider")
            raise HTTPException(status_code=429, detail=f"Airport data lookup for {icao} rate limited by the provider")

        #when no airport data is found for the given ICAO code, the provider returns a 404
        if response.status_code == 404:
            print(f"Airport {icao} not found")
            raise HTTPException(status_code=404, detail=f"Airport {icao} not found")

        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()

        payload = response.json()

        # converting the json object into a CompleteAirportInfo(BaseModel) object
        return CompleteAirportInfo.model_validate(payload)

    # handled HTTPExceptions get CORS headers; an unhandled exception would reach the browser only as net::ERR_FAILED
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Airport data provider timed out")
    except httpx.HTTPStatusError as e:
        # path only: the AirLabs key is in the query string
        print(f"Provider error {e.response.status_code}")
        raise HTTPException(status_code=502, detail="Airport data provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact airport data provider")
    # json parsing error or Pydantic model validation error
    except ValueError as e:
        print(f"Unexpected provider response: {str(e)[:500]}")
        raise HTTPException(status_code=502, detail="Could not retrieve valid airport data")
    # except Exception as e:
    #         print(repr(e))
    #         raise 



