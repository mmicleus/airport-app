from fastapi import FastAPI,Depends, Request,Body,APIRouter
from config import settings

# DEMO_MODE=true serves recorded data (services/demo.py) instead of calling the flight APIs (services/network.py);
# both modules provide the same functions
if settings.DEMO_MODE:
    from services.demo import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
else:
    from services.network import getScheduledFlights,get_airline_logo,get_airport_suggestions,get_flight_data,get_airport_data
from contextlib import asynccontextmanager
import httpx
from typing import Annotated
from pydantic import TypeAdapter,AfterValidator
from models import AirlineData,Flight,AirportData,AirportScheduleResponse,AirlineLogoResponse,AirportSuggestionsResponse,AirLabsFlightResponse,CompleteAirportInfo
from fastapi.middleware.cors import CORSMiddleware
from utility import validate_datetime



@asynccontextmanager
async def lifespan(app:FastAPI):
    # creating a single httpx.AsyncClient object for all http requests
    #this means one single connection for all http requests
    app.state.http_client = httpx.AsyncClient(timeout=10.0)
    yield
    await app.state.http_client.aclose()



# dependency method for all requests
def getAsyncClient(request:Request) -> httpx.AsyncClient:
    return request.app.state.http_client

asyncClientDep = Annotated[httpx.AsyncClient,Depends(getAsyncClient)]






app = FastAPI(lifespan=lifespan)

# serving the frontend under /app (the Angular app is built into backend/dist)

router = APIRouter()

router.frontend("/", directory="dist", fallback="index.html")
app.include_router(router, prefix="/app")


# this will allow request from a different origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    # allow_origins=settings.ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# https://aerodatabox.p.rapidapi.com/flights/airports/icao/LUKK/2026-11-11T18:00/2026-11-12T05:00?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true


# tells the frontend whether it is looking at recorded demo data
@app.get("/status")
async def getStatus():
    return {"demo": settings.DEMO_MODE}



@app.get("/airports/{icao}/schedule",response_model=AirportScheduleResponse)
async def getFlights(httpClient:asyncClientDep,icao:str,start:Annotated[str,AfterValidator(validate_datetime)],end:Annotated[str,AfterValidator(validate_datetime)]):
    # airportData = {
    #     "icao":"LUKK"
    # }

    # "2026-11-11T18:00","2026-11-12T05:00"

    result = await getScheduledFlights(httpClient,icao,start,end)

    return result

# cache for airline logos to avoid fetching the same logo multiple times
logos_cache = {}

# maximum number of logos to cache
max_cache_size = 5000  
# fetches the airline's logo and returns it as part of an object
# {name:path} lets an airline name contain "/" (the encoded %2F is decoded before routing)
@app.get("/airlines/{name:path}/logo",response_model=AirlineLogoResponse)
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
@app.get("/airports/suggestions",response_model=AirportSuggestionsResponse)
async def getAirportSuggestions(httpClient:asyncClientDep,name:str):

    # will return the airline logo url or an empty string if not available
    result = await get_airport_suggestions(httpClient,name)


    return result


# fetches a list of airports matching the name provided 
@app.get("/airports/{icao}",response_model=CompleteAirportInfo)
async def getAirportInfo(httpClient:asyncClientDep,icao:str):

    # will return the airline logo url or an empty string if not available
    result = await get_airport_data(httpClient,icao)


    return result


# fetches flight data including exact coordinates for the live flight tracking functionality
@app.get("/flights/{iata}",response_model=AirLabsFlightResponse)
async def getFlightData(httpClient:asyncClientDep,iata:str):

    # will return the airline logo url or an empty string if not available
    result = await get_flight_data(httpClient,iata)


    return result


# @app.get("/scheduled_flights/{icao}/{startingTime}/{endingTime}")
# async def getFlights(httpClient:asyncClientDep,icao:str,startingTime:str,endingTime:str):
#     # airportData = {
#     #     "icao":"LUKK"
#     # }

#     # "2026-11-11T18:00","2026-11-12T05:00"

#     result = await getScheduledFlights(httpClient,icao,startingTime,endingTime)

#     return result



# @app.get("/airline_logo")
# async def getAirlineLogo(httpClient:asyncClientDep,name:str):

#     result = await get_airline_logo(httpClient,name)
#     return result


# @app.get("/get_page_data")
# async def getPageData(httpClient:asyncClientDep,flights:Annotated[list[Flight],Body()],type:Annotated[str,Body()],airport:Annotated[AirportData,Body()]):

#     flightsArgument = TypeAdapter(list[Flight])

 
#     flights2 = flightsArgument.validate_python( [
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGSS", "iata": "STN", "name": "London",
#                 "location": {"lat": 51.885, "lon": 0.234999},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:45Z", "local": "2026-11-12 08:45+00:00"},
#             "revisedTime": {"utc": "2026-11-12 08:46Z", "local": "2026-11-12 08:46+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:01Z", "local": "2026-11-12 09:01+00:00"},
#             "terminal": "1", "gate": "43", "runway": "04",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:05Z", "local": "2026-11-12 10:05+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:03Z", "local": "2026-11-12 10:03+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:56Z", "local": "2026-11-12 09:56+00:00"},
#             "terminal": "1", "baggageBelt": "10",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "FR 31", "callSign": "RYR1DH", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "9H-QDY", "modeS": "4D224E", "model": "Boeing 737-800"},
#         "airline": {"name": "Ryanair", "iata": "FR", "icao": "RYR"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "ENGM", "iata": "OSL", "name": "Oslo",
#                 "location": {"lat": 60.1939, "lon": 11.100399},
#                 "countryCode": "no", "timeZone": "Europe/Oslo",
#             },
#             "scheduledTime": {"utc": "2026-11-12 07:25Z", "local": "2026-11-12 08:25+01:00"},
#             "revisedTime": {"utc": "2026-11-12 07:24Z", "local": "2026-11-12 08:24+01:00"},
#             "runwayTime": {"utc": "2026-11-12 08:13Z", "local": "2026-11-12 09:13+01:00"},
#             "checkInDesk": "4-7", "gate": "F19",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:00Z", "local": "2026-11-12 10:00+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:05Z", "local": "2026-11-12 10:05+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:01Z", "local": "2026-11-12 10:01+00:00"},
#             "terminal": "1", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "SK 4603", "callSign": "SAS24Y", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "SE-ROE", "modeS": "4AC9E5", "model": "Airbus A320 NEO"},
#         "airline": {"name": "SAS", "iata": "SK", "icao": "SAS"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EDDM", "iata": "MUC", "name": "Munich",
#                 "location": {"lat": 48.3538, "lon": 11.7861},
#                 "countryCode": "de", "timeZone": "Europe/Berlin",
#             },
#             "scheduledTime": {"utc": "2026-11-12 07:30Z", "local": "2026-11-12 08:30+01:00"},
#             "revisedTime": {"utc": "2026-11-12 07:30Z", "local": "2026-11-12 08:30+01:00"},
#             "runwayTime": {"utc": "2026-11-12 07:54Z", "local": "2026-11-12 08:54+01:00"},
#             "terminal": "2", "runway": "26R",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:05Z", "local": "2026-11-12 10:05+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:07Z", "local": "2026-11-12 10:07+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:01Z", "local": "2026-11-12 10:01+00:00"},
#             "terminal": "1", "baggageBelt": "4",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "VL 2516", "callSign": "LHX2516", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "D-ABGK", "modeS": "3C48EB", "model": "Airbus A319"},
#         "airline": {"name": "Lufthansa City", "iata": "VL", "icao": "LHX"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "BIKF", "iata": "KEF", "name": "Reykjavik",
#                 "location": {"lat": 63.985, "lon": -22.6056},
#                 "countryCode": "is", "timeZone": "Atlantic/Reykjavik",
#             },
#             "scheduledTime": {"utc": "2026-11-12 07:40Z", "local": "2026-11-12 07:40+00:00"},
#             "revisedTime": {"utc": "2026-11-12 07:53Z", "local": "2026-11-12 07:53+00:00"},
#             "runwayTime": {"utc": "2026-11-12 08:04Z", "local": "2026-11-12 08:04+00:00"},
#             "gate": "D31",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:08Z", "local": "2026-11-12 10:08+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:06Z", "local": "2026-11-12 10:06+00:00"},
#             "terminal": "1", "baggageBelt": "5",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "FI 416", "callSign": "ICE416", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "TF-ICD", "modeS": "4CC548", "model": "Boeing 737"},
#         "airline": {"name": "Icelandair", "iata": "FI", "icao": "ICE"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGPF", "iata": "GLA", "name": "Glasgow",
#                 "location": {"lat": 55.8719, "lon": -4.43306},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:25Z", "local": "2026-11-12 09:25+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:44Z", "local": "2026-11-12 09:44+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:44Z", "local": "2026-11-12 09:44+00:00"},
#             "terminal": "M", "runway": "23",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:25Z", "local": "2026-11-12 10:25+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:23Z", "local": "2026-11-12 10:23+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:16Z", "local": "2026-11-12 10:16+00:00"},
#             "terminal": "1", "baggageBelt": "5", "runway": "28",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "FR 5562", "callSign": "RYR20JH", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "EI-IHY", "modeS": "4CAE4B", "model": "Boeing 737 MAX 8"},
#         "airline": {"name": "Ryanair", "iata": "FR", "icao": "RYR"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGKK", "iata": "LGW", "name": "London",
#                 "location": {"lat": 51.1481, "lon": -0.190277},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:16Z", "local": "2026-11-12 09:16+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:16Z", "local": "2026-11-12 09:16+00:00"},
#             "terminal": "S", "runway": "08R",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:10Z", "local": "2026-11-12 10:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:24Z", "local": "2026-11-12 10:24+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:18Z", "local": "2026-11-12 10:18+00:00"},
#             "terminal": "1", "baggageBelt": "7", "runway": "28",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "FR 115", "callSign": "RYR81FZ", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "9H-QCB", "modeS": "4D2212", "model": "Boeing 737"},
#         "airline": {"name": "Ryanair", "iata": "FR", "icao": "RYR"},
#     },
#     {
#         "departure": {"airport": {"name": "Amsterdam"}, "quality": []},
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:26Z", "local": "2026-11-12 10:26+00:00"},
#             "terminal": "2", "baggageBelt": "4",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "QR 8266", "callSign": "EIN603", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"reg": "EI-DEF", "modeS": "4CA217", "model": "Airbus A320"},
#         "airline": {"name": "Qatar", "iata": "QR", "icao": "QTR"},
#     },
#     {
#         "departure": {"airport": {"name": "Amsterdam"}, "quality": []},
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:26Z", "local": "2026-11-12 10:26+00:00"},
#             "terminal": "2", "baggageBelt": "4",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "AA 8051", "callSign": "EIN603", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"reg": "EI-DEF", "modeS": "4CA217", "model": "Airbus A320"},
#         "airline": {"name": "American", "iata": "AA", "icao": "AAL"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EHAM", "iata": "AMS", "name": "Amsterdam",
#                 "location": {"lat": 52.3086, "lon": 4.763889},
#                 "countryCode": "nl", "timeZone": "Europe/Amsterdam",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:35Z", "local": "2026-11-12 09:35+01:00"},
#             "revisedTime": {"utc": "2026-11-12 08:41Z", "local": "2026-11-12 09:41+01:00"},
#             "runwayTime": {"utc": "2026-11-12 09:02Z", "local": "2026-11-12 10:02+01:00"},
#             "terminal": "3", "checkInDesk": "19", "gate": "D18", "runway": "36L",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:26Z", "local": "2026-11-12 10:26+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:20Z", "local": "2026-11-12 10:20+00:00"},
#             "terminal": "2", "baggageBelt": "4",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "EI 603", "callSign": "EIN603", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "EI-DEF", "modeS": "4CA217", "model": "Airbus A320"},
#         "airline": {"name": "Aer Lingus", "iata": "EI", "icao": "EIN"},
#     },
#     {
#         "departure": {"airport": {"name": "Amsterdam"}, "quality": []},
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:26Z", "local": "2026-11-12 10:26+00:00"},
#             "terminal": "2", "baggageBelt": "4",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "B6 6883", "callSign": "EIN603", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"reg": "EI-DEF", "modeS": "4CA217", "model": "Airbus A320"},
#         "airline": {"name": "JetBlue", "iata": "B6", "icao": "JBU"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLL", "iata": "LHR", "name": "London",
#                 "location": {"lat": 51.4706, "lon": -0.461941},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:30Z", "local": "2026-11-12 09:30+00:00"},
#             "terminal": "2", "checkInDesk": "C",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:27Z", "local": "2026-11-12 10:27+00:00"},
#             "terminal": "2", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "EI 153", "callSign": "EIN15M", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "EI-NSH", "modeS": "4CAED8", "model": "Airbus A320 NEO"},
#         "airline": {"name": "Aer Lingus", "iata": "EI", "icao": "EIN"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLL", "iata": "LHR", "name": "London",
#                 "location": {"lat": 51.4706, "lon": -0.461941},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:30Z", "local": "2026-11-12 09:30+00:00"},
#             "terminal": "2", "checkInDesk": "C",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "terminal": "2", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "AC 6897", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"model": "Airbus A320 NEO"},
#         "airline": {"name": "Air Canada", "iata": "AC", "icao": "ACA"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLL", "iata": "LHR", "name": "London",
#                 "location": {"lat": 51.4706, "lon": -0.461941},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:30Z", "local": "2026-11-12 09:30+00:00"},
#             "runwayTime": {"utc": "2026-11-12 08:56Z", "local": "2026-11-12 08:56+00:00"},
#             "terminal": "2", "checkInDesk": "C",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:48Z", "local": "2026-11-12 09:48+00:00"},
#             "terminal": "2", "baggageBelt": "3", "runway": "28",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "BA 5953", "callSign": "BAW828Y", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"reg": "G-EUUH", "modeS": "4009C5", "model": "Airbus A320 NEO"},
#         "airline": {"name": "British", "iata": "BA", "icao": "BAW"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLL", "iata": "LHR", "name": "London",
#                 "location": {"lat": 51.4706, "lon": -0.461941},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:30Z", "local": "2026-11-12 09:30+00:00"},
#             "terminal": "2", "checkInDesk": "C",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "terminal": "2", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "AA 8035", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"model": "Airbus A320 NEO"},
#         "airline": {"name": "American", "iata": "AA", "icao": "AAL"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLL", "iata": "LHR", "name": "London",
#                 "location": {"lat": 51.4706, "lon": -0.461941},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 08:50Z", "local": "2026-11-12 08:50+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:30Z", "local": "2026-11-12 09:30+00:00"},
#             "terminal": "2", "checkInDesk": "C",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:15Z", "local": "2026-11-12 10:15+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "terminal": "2", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "QR 9660", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"model": "Airbus A320 NEO"},
#         "airline": {"name": "Qatar", "iata": "QR", "icao": "QTR"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLC", "iata": "LCY", "name": "London",
#                 "location": {"lat": 51.5053, "lon": 0.055277},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:18Z", "local": "2026-11-12 09:18+00:00"},
#             "gate": "4", "runway": "27",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:30Z", "local": "2026-11-12 10:30+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:33Z", "local": "2026-11-12 10:33+00:00"},
#             "terminal": "2", "baggageBelt": "3",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "EI 8362", "callSign": "CFE91C", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"reg": "G-LCYK", "modeS": "406230", "model": "Embraer 190"},
#         "airline": {"name": "Aer Lingus", "iata": "EI", "icao": "EIN"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGLC", "iata": "LCY", "name": "London",
#                 "location": {"lat": 51.5053, "lon": 0.055277},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:18Z", "local": "2026-11-12 09:18+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:27Z", "local": "2026-11-12 09:27+00:00"},
#             "gate": "4", "runway": "27",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:30Z", "local": "2026-11-12 10:30+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:33Z", "local": "2026-11-12 10:33+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:25Z", "local": "2026-11-12 10:25+00:00"},
#             "terminal": "2", "baggageBelt": "3", "runway": "28",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "BA 4462", "callSign": "CFE91C", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "G-LCYK", "modeS": "406230", "model": "Embraer 190"},
#         "airline": {"name": "British", "iata": "BA", "icao": "BAW"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGBB", "iata": "BHX", "name": "Birmingham",
#                 "location": {"lat": 52.4539, "lon": -1.748029},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "gate": "56",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:30Z", "local": "2026-11-12 10:30+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:38Z", "local": "2026-11-12 10:38+00:00"},
#             "terminal": "2", "baggageBelt": "6",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "BA 8931", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"model": "ATR 72"},
#         "airline": {"name": "British", "iata": "BA", "icao": "BAW"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGBB", "iata": "BHX", "name": "Birmingham",
#                 "location": {"lat": 52.4539, "lon": -1.748029},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "gate": "56",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:30Z", "local": "2026-11-12 10:30+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:38Z", "local": "2026-11-12 10:38+00:00"},
#             "terminal": "2", "baggageBelt": "6",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "QR 9653", "status": "Arrived",
#         "codeshareStatus": "IsCodeshared", "isCargo": False,
#         "aircraft": {"model": "ATR 72"},
#         "airline": {"name": "Qatar", "iata": "QR", "icao": "QTR"},
#     },
#     {
#         "departure": {
#             "airport": {
#                 "icao": "EGBB", "iata": "BHX", "name": "Birmingham",
#                 "location": {"lat": 52.4539, "lon": -1.748029},
#                 "countryCode": "gb", "timeZone": "Europe/London",
#             },
#             "scheduledTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "revisedTime": {"utc": "2026-11-12 09:10Z", "local": "2026-11-12 09:10+00:00"},
#             "runwayTime": {"utc": "2026-11-12 09:39Z", "local": "2026-11-12 09:39+00:00"},
#             "gate": "56", "runway": "33",
#             "quality": ["Basic", "Live"],
#         },
#         "arrival": {
#             "scheduledTime": {"utc": "2026-11-12 10:30Z", "local": "2026-11-12 10:30+00:00"},
#             "revisedTime": {"utc": "2026-11-12 10:38Z", "local": "2026-11-12 10:38+00:00"},
#             "runwayTime": {"utc": "2026-11-12 10:32Z", "local": "2026-11-12 10:32+00:00"},
#             "terminal": "2", "baggageBelt": "6", "runway": "28",
#             "quality": ["Basic", "Live"],
#         },
#         "number": "EI 3265", "callSign": "EAI65Y", "status": "Arrived",
#         "codeshareStatus": "IsOperator", "isCargo": False,
#         "aircraft": {"reg": "EI-HDI", "modeS": "4CAD9F", "model": "ATR 72"},
#         "airline": {"name": "Aer Lingus", "iata": "EI", "icao": "EIN"},
#     },
# ])

#     airport2 = AirportData.model_validate({
#     "icao": "EIDW",
#     "iata": "DUB",
#     "name": "Dublin ",
#     "shortName": "Dublin",
#     "municipalityName": "Dublin",
#     "location": {
#         "lat": 53.4213,
#         "lon": -6.27007,
#     },
#     "countryCode": "IE",
#     "localCode": "",
# })
    
#     result = await get_page_data(httpClient,type,airport)
#     return result
