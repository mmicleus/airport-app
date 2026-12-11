from fastapi import Depends, HTTPException, Path,Query, Request,APIRouter
from config import settings

# DEMO_MODE=true serves recorded data (services/demo.py) instead of calling the flight APIs (services/network.py);
# both modules provide the same functions
if settings.DEMO_MODE:
    from services.demo import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
else:
    from services.network import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
import httpx
from typing import Annotated
from pydantic import AfterValidator
from models import AirportScheduleResponse,AirlineLogoResponse,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from utility import validate_datetime,isValidICAO,isBefore,getTimeRangeInHours


# dependency method for all requests
def getAsyncClient(request:Request) -> httpx.AsyncClient:
    return request.app.state.http_client

asyncClientDep = Annotated[httpx.AsyncClient,Depends(getAsyncClient)]

endpoint_router = APIRouter()


# tells the frontend whether it is looking at recorded demo data
@endpoint_router.get("/status")
async def getStatus():
    return {"demo": settings.DEMO_MODE}



@endpoint_router.get("/airports/{icao}/schedule",response_model=AirportScheduleResponse)
async def getFlights(httpClient:asyncClientDep,icao:str,start:Annotated[str,AfterValidator(validate_datetime)],end:Annotated[str,AfterValidator(validate_datetime)]):

    # validation
     # ICAO codes are 4-letter uppercase alphanumeric strings
    if not isValidICAO(icao.upper()):
        raise HTTPException(status_code=422, detail="Invalid ICAO code. Must be a 4-letter uppercase alphanumeric string.")

    #checking if the start time is before the end time
    if not isBefore(start, end):
        raise HTTPException(status_code=422, detail="Invalid time range. Start time must be before end time.")

    if getTimeRangeInHours(start,end) > 12:
        raise HTTPException(status_code=422, detail="Invalid time range. The maximum allowed time range is 12 hours.")
   
    result = await getScheduledFlights(httpClient,icao,start,end)

    return result

# cache for airline logos to avoid fetching the same logo multiple times
logos_cache = {}

# maximum number of logos to cache
max_cache_size = 5000  
# fetches the airline's logo and returns it as part of an object
# {name:path} lets an airline name contain "/" (the encoded %2F is decoded before routing)
@endpoint_router.get("/airlines/{name:path}/logo",response_model=AirlineLogoResponse)
async def getAirlineLogo(httpClient:asyncClientDep,name:Annotated[str,Path(min_length=2,max_length=100)]):

    if name in logos_cache:
        result = logos_cache[name]
        print(f"Using cached logo for {name}")
    else:
    # will return the airline logo url or an empty string if not available
        result = await get_airline_logo(httpClient,name)
        if result is not None and len(logos_cache) < max_cache_size:
            logos_cache[name] = result
            print(f"Caching logo for {name}")

    return AirlineLogoResponse(logo_url=result or "")



# fetches a list of airports matching the name provided 
@endpoint_router.get("/airports/suggestions",response_model=AirportSuggestionsResponse)
async def getAirportSuggestions(httpClient:asyncClientDep,name:Annotated[str,Query(min_length=3,max_length=60)]  ):
    result = await get_airport_suggestions(httpClient,name)

    return result


# fetches an airport's details
@endpoint_router.get("/airports/{icao}",response_model=CompleteAirportInfo)
async def getAirportInfo(httpClient:asyncClientDep,icao:str):
    # input validation: ICAO codes are 4-letter uppercase alphanumeric strings
    if not isValidICAO(icao.upper()):
            raise HTTPException(status_code=422, detail="Invalid ICAO code. Must be a 4-letter uppercase alphanumeric string.")

    result = await get_airport_data(httpClient,icao)
    return result


# fetches flight data including exact coordinates for the live flight tracking functionality
@endpoint_router.get("/flights/{iata}",response_model=AirLabsFlightResponse)
async def getFlightData(httpClient:asyncClientDep,iata:Annotated[str,Path(min_length=2,max_length=10)]):
    result = await get_flight_data(httpClient,iata)
    return result