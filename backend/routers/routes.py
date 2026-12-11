from fastapi import Depends, Header, HTTPException, Path,Query, Request,APIRouter
from config import settings
from types import ModuleType

# two data sources with the same functions: services/network.py calls the flight APIs (live),
# services/demo.py answers from the recorded data in demo_data/ (demo)
from services import network
try:
    from services import demo
except RuntimeError as e:
    # no recorded data: live still works, demo is unavailable
    if settings.DEMO_MODE:
        raise
    print(f"Demo data unavailable: {e}")
    demo = None
import httpx
from typing import Annotated
from pydantic import AfterValidator
from models import AirportScheduleResponse,AirlineLogoResponse,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from utility import validate_datetime,isValidICAO,isBefore,getTimeRangeInHours


# dependency method for all requests
def getAsyncClient(request:Request) -> httpx.AsyncClient:
    return request.app.state.http_client

asyncClientDep = Annotated[httpx.AsyncClient,Depends(getAsyncClient)]


# DEMO_MODE=true makes the server demo-only (no API keys needed); otherwise both modes are available
LIVE_AVAILABLE = not settings.DEMO_MODE

# picks each request's data source from the X-Data-Mode header, which the frontend sets from the
# visitor's DEMO/LIVE toggle. Live is the default; a mode the server can't serve falls back to the other
def getDataSource(x_data_mode: Annotated[str | None, Header()] = None) -> ModuleType:
    wants_demo = (x_data_mode or "").strip().lower() == "demo"
    if demo is not None and (wants_demo or not LIVE_AVAILABLE):
        return demo
    return network

dataSourceDep = Annotated[ModuleType, Depends(getDataSource)]

endpoint_router = APIRouter()


# tells the frontend which mode this request was served in, and which modes the server offers
@endpoint_router.get("/status")
async def getStatus(source: dataSourceDep):
    return {"demo": source is demo, "liveAvailable": LIVE_AVAILABLE, "demoAvailable": demo is not None}



@endpoint_router.get("/airports/{icao}/schedule",response_model=AirportScheduleResponse)
async def getFlights(httpClient:asyncClientDep,source:dataSourceDep,icao:str,start:Annotated[str,AfterValidator(validate_datetime)],end:Annotated[str,AfterValidator(validate_datetime)]):

    # validation
     # ICAO codes are 4-letter uppercase alphanumeric strings
    if not isValidICAO(icao.upper()):
        raise HTTPException(status_code=422, detail="Invalid ICAO code. Must be a 4-letter uppercase alphanumeric string.")

    #checking if the start time is before the end time
    if not isBefore(start, end):
        raise HTTPException(status_code=422, detail="Invalid time range. Start time must be before end time.")

    if getTimeRangeInHours(start,end) > 12:
        raise HTTPException(status_code=422, detail="Invalid time range. The maximum allowed time range is 12 hours.")
   
    result = await source.getScheduledFlights(httpClient,icao,start,end)

    return result

# cache for airline logos to avoid fetching the same logo multiple times
logos_cache = {}

# maximum number of logos to cache
max_cache_size = 5000  
# fetches the airline's logo and returns it as part of an object
# {name:path} lets an airline name contain "/" (the encoded %2F is decoded before routing)
@endpoint_router.get("/airlines/{name:path}/logo",response_model=AirlineLogoResponse)
async def getAirlineLogo(httpClient:asyncClientDep,source:dataSourceDep,name:Annotated[str,Path(min_length=2,max_length=100)]):

    # the cache is for live lookups only: demo logos are an in-memory lookup and must not fill the live cache
    live = source is network

    if live and name in logos_cache:
        result = logos_cache[name]
        print(f"Using cached logo for {name}")
    else:
    # will return the airline logo url or an empty string if not available
        result = await source.get_airline_logo(httpClient,name)
        if live and result is not None and len(logos_cache) < max_cache_size:
            logos_cache[name] = result
            print(f"Caching logo for {name}")

    return AirlineLogoResponse(logo_url=result or "")



# fetches a list of airports matching the name provided 
@endpoint_router.get("/airports/suggestions",response_model=AirportSuggestionsResponse)
async def getAirportSuggestions(httpClient:asyncClientDep,source:dataSourceDep,name:Annotated[str,Query(min_length=3,max_length=60)]  ):
    result = await source.get_airport_suggestions(httpClient,name)

    return result


# fetches an airport's details
@endpoint_router.get("/airports/{icao}",response_model=CompleteAirportInfo)
async def getAirportInfo(httpClient:asyncClientDep,source:dataSourceDep,icao:str):
    # input validation: ICAO codes are 4-letter uppercase alphanumeric strings
    if not isValidICAO(icao.upper()):
            raise HTTPException(status_code=422, detail="Invalid ICAO code. Must be a 4-letter uppercase alphanumeric string.")

    result = await source.get_airport_data(httpClient,icao)
    return result


# fetches flight data including exact coordinates for the live flight tracking functionality
@endpoint_router.get("/flights/{iata}",response_model=AirLabsFlightResponse)
async def getFlightData(httpClient:asyncClientDep,source:dataSourceDep,iata:Annotated[str,Path(min_length=2,max_length=10)]):
    result = await source.get_flight_data(httpClient,iata)
    return result