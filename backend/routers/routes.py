from fastapi import Depends, Request,Body,APIRouter
from config import settings

# DEMO_MODE=true serves recorded data (services/demo.py) instead of calling the flight APIs (services/network.py);
# both modules provide the same functions
if settings.DEMO_MODE:
    from services.demo import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
else:
    from services.network import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
import httpx
from typing import Annotated
from pydantic import TypeAdapter,AfterValidator
from models import AirlineData,Flight,AirportData,AirportScheduleResponse,AirlineLogoResponse,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from utility import validate_datetime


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
    result = await getScheduledFlights(httpClient,icao,start,end)

    return result

# cache for airline logos to avoid fetching the same logo multiple times
logos_cache = {}

# maximum number of logos to cache
max_cache_size = 5000  
# fetches the airline's logo and returns it as part of an object
# {name:path} lets an airline name contain "/" (the encoded %2F is decoded before routing)
@endpoint_router.get("/airlines/{name:path}/logo",response_model=AirlineLogoResponse)
async def getAirlineLogo(httpClient:asyncClientDep,name:str):

    if name in logos_cache:
        result = logos_cache[name]
        print(f"Using cached logo for {name}")
    else:
    # will return the airline logo url or an empty string if not available
        result = await get_airline_logo(httpClient,name)
        if result and len(logos_cache) < max_cache_size:
            logos_cache[name] = result
            print(f"Caching logo for {name}")

    return AirlineLogoResponse(logo_url=result)



# fetches a list of airports matching the name provided 
@endpoint_router.get("/airports/suggestions",response_model=AirportSuggestionsResponse)
async def getAirportSuggestions(httpClient:asyncClientDep,name:str):

    result = await get_airport_suggestions(httpClient,name)


    return result


# fetches a list of airports matching the name provided 
@endpoint_router.get("/airports/{icao}",response_model=CompleteAirportInfo)
async def getAirportInfo(httpClient:asyncClientDep,icao:str):

    result = await get_airport_data(httpClient,icao)


    return result


# fetches flight data including exact coordinates for the live flight tracking functionality
@endpoint_router.get("/flights/{iata}",response_model=AirLabsFlightResponse)
async def getFlightData(httpClient:asyncClientDep,iata:str):

    result = await get_flight_data(httpClient,iata)


    return result