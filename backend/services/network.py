import asyncio

import httpx
from pydantic import TypeAdapter
from config import settings

from models import AirlineData, AirportData, CompleteFlightData, Flight,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from fastapi import HTTPException
import re


# get the departure and arrival schedule for a specific airport
async def getScheduledFlights(client:httpx.AsyncClient,icao:str, startingTime:str, endingTime:str):
    
    # raise exception if RAPID API KEY not found
    if (not settings.RAPID_API_KEY2):
      raise Exception("Configure RAPID_API_KEY2 to load airport schedules.")


    headers = {
        "X-RapidAPI-Key": settings.RAPID_API_KEY2,
        "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"
    }

    # the request url
    url = f"{settings.FLIGHTS_API_URL}{icao}/{startingTime}/{endingTime}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true"

    print(url)

    try:
        result = await client.get(url,headers=headers)
        result.raise_for_status()
        data = result.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Flight data provider timed out")
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Flight data provider returned an error")
    except (httpx.RequestError, ValueError):
        raise HTTPException(status_code=502, detail="Could not retrieve valid flight data")

    print(data)
    return data





# will return the airline logo url or an empty string if not available
async def get_airline_logo(client: httpx.AsyncClient, airline_name: str) -> str:

    AirlineDataResponse = TypeAdapter(list[AirlineData])

    if (not settings.RAPID_API_KEY1):
        raise Exception("Configure RAPID_API_KEY1 to load airport schedules.")

    headers = {
            "X-RapidAPI-Key": settings.RAPID_API_KEY1,
            "X-RapidAPI-Host": "airlines-by-api-ninjas.p.rapidapi.com"
        }

    queryParams = {
        "name":airline_name
    }

    """Equivalent of this.getAirlineLogo(). Adjust the path/params to your logo API."""

    #  return this.http.get<AirlineDataResponse>(env.AIRLINES_API_URL,{headers:headerParams,params:new HttpParams().set('name',name)});

    url = f"{settings.AIRLINES_API_URL}"

       
    try:
        response = await client.get(url, params=queryParams,headers=headers)
        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()
        # converting the raw json response to list[AirlineData]
        result = AirlineDataResponse.validate_python(response.json())
    except (httpx.HTTPError, ValueError):
        return ""   # a failed lookup just means "no logo"


    return result[0].logo_url if result else ""



# will return a list of airports matching the name provided
async def get_airport_suggestions(client: httpx.AsyncClient, name: str) -> AirportSuggestionsResponse:


    if (not settings.RAPID_API_KEY2):
        raise HTTPException(status_code=503,detail = "Airport suggestions are temorarily unavailable")

    headers = {
            "X-RapidAPI-Key": settings.RAPID_API_KEY2,
            "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"
        }

    queryParams = {
        "q":name,
        "limit":8
    }



    url = f"{settings.AIRPORT_SUGGESTIONS_API_URL}"

       
    try:
        response = await client.get(url, params=queryParams,headers=headers)
        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()

        payload = response.json()

        # converting the json object into a AirportSuggestionsResponse(BaseModel) object
        return AirportSuggestionsResponse.model_validate(payload)

    
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Airport suggestions provider timed out")
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Airport suggestions provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact airport suggestions provider")
    # json parsing error or Pydantic model validation error
    except ValueError:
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
        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()

        payload = response.json()

        # converting the json object into a AirLabsFlightResponse(BaseModel) object
        return AirLabsFlightResponse.model_validate(payload)

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Flight data provider timed out")
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Flight data provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact flight data provider")
    # json parsing error or Pydantic model validation error
    except ValueError:
        raise HTTPException(status_code=502, detail="Could not retrieve valid flight data")
    # except Exception as e:
    #         print(repr(e))
    #         raise 




async def get_airport_data(client: httpx.AsyncClient, icao: str) -> CompleteAirportInfo:

    # if API KEY not found
    if (not settings.RAPID_API_KEY2):
        raise HTTPException(status_code=503,detail = "Airport data is temorarily unavailable")


    queryParams = {
            "withTime":"true"
        }


    headerParams = {'X-RapidAPI-Key': settings.RAPID_API_KEY2,
                    'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'
                    };

    url = f"{settings.AIRPORT_API_URL}/{icao}"

       
    try:
        response = await client.get(url, params=queryParams,headers=headerParams)

        # pass the rate limit on as a 429, so the frontend can retry
        if response.status_code == 429:
            print(f"Airport lookup for {icao} rate limited by the provider")
            raise HTTPException(status_code=429, detail="Airport data provider rate limit reached, try again shortly")

        # raise an error if an error status code received (3xx , 4xx or 5xx)
        response.raise_for_status()

        payload = response.json()

        # converting the json object into a AirLabsFlightResponse(BaseModel) object
        return CompleteAirportInfo.model_validate(payload)

    # handled HTTPExceptions get CORS headers; an unhandled exception would reach the browser only as net::ERR_FAILED
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Airport data provider timed out")
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Airport data provider returned an error")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not contact airport data provider")
    # json parsing error or Pydantic model validation error
    except ValueError:
        raise HTTPException(status_code=502, detail="Could not retrieve valid airport data")
    # except Exception as e:
    #         print(repr(e))
    #         raise 







# async def get_page_data(
#     client: httpx.AsyncClient,
#     flights: list[Flight],
#     type: str,
#     airport_data: AirportData,
# ) -> list[CompleteFlightData]:
#     if not flights:
#         return []

#     # get a list of all unique airline names
#     names = list({f.airline.name for f in flights})
#     # for each airline name, get its logo by calling get_airline_logo
#     results = await asyncio.gather(*(get_airline_logo(client, n) for n in names))

#     # create a dictionary of airline_name : logo_url pairs
#     logos = {name: (r[0].logo_url if r else None) for name, r in zip(names, results)}

# # return a list of CompleteFlightData objects containing the logo of each airline
#     return [
#         CompleteFlightData(
#             logo=logos[flight.airline.name],
#             flight=flight,
#             type=type,
#             airport=airport_data,
#         )
#         for flight in flights
#     ]
  


# def getScheduledFlights(airportData:AirportData, startingTime:string, endingTime:string):Observable<AirportScheduleResponse>{
#     if (!env.RAPID_API_KEY2) {
#       return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to load airport schedules.'));
#     }

#     let url = `${env.FLIGHTS_API_URL}${airportData.icao}/${startingTime}/${endingTime}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true`;
#     console.log("New Url:" + url);

#     let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
#     'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});
    
#     return this.http.get<AirportScheduleResponse>(url,{headers:headerParams})
#   }