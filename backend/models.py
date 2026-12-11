from pydantic import BaseModel


# ---------- Schedule / flights ----------

class Airline(BaseModel):
    name: str
    iata: str | None = None
    icao: str | None = None


class Aircraft(BaseModel):
    model: str | None = None
    reg: str | None = None
    modeS: str | None = None


class Airport(BaseModel):
    icao: str | None = None
    iata: str | None = None
    name: str


class ScheduledTime(BaseModel):
    utc: str
    local: str


class RevisedTime(BaseModel):
    utc: str
    local: str


class TimeAndLocationData(BaseModel):
    airport: Airport | None = None

    scheduledTimeLocal: str | None = None
    scheduledTimeUtc: str | None = None
    actualTimeLocal: str | None = None
    actualTimeUtc: str | None = None
    actualTime: RevisedTime | None = None      # actualTime?
    scheduledTime: ScheduledTime | None = None
    revisedTime: RevisedTime | None = None
    # actual takeoff (departure side) or landing (arrival side) time, once known
    runwayTime: RevisedTime | None = None

    terminal: str | None = None
    gate: str | None = None
    baggageBelt: str | None = None
    quality: list[str]
    checkInDesk: str | None = None


class Flight(BaseModel):
    departure: TimeAndLocationData
    arrival: TimeAndLocationData
    number: str
    status: str
    codeshareStatus: str
    isCargo: bool
    aircraft: Aircraft | None = None
    airline: Airline


class AirportScheduleResponse(BaseModel):
    departures: list[Flight]
    arrivals: list[Flight]


# ---------- Airports ----------

class Coordinates(BaseModel):
    lat: float
    lon: float


class AirportData(BaseModel):
    countryCode: str
    iata: str
    icao: str
    localCode: str | None = None
    location: Coordinates
    municipalityName: str
    name: str
    shortName: str


class AirportSuggestionsResponse(BaseModel):
    items: list[AirportData]
    searchBy: str


class TimeInfo(BaseModel):
    utc: str
    local: str


class CurrentTime(BaseModel):
    time: TimeInfo
    timeZoneId: str


class Elevation(BaseModel):
    feet: float
    km: float
    meter: float
    mile: float
    nm: float


class CodeAndName(BaseModel):
    code: str
    name: str


# the provider leaves out links it doesn't have (e.g. no webSite for GMMX)
class AirportUrls(BaseModel):
    webSite: str | None = None
    wikipedia: str | None = None
    googleMaps: str | None = None
    flightRadar: str | None = None


# required: what the app can't work without (map position, schedule time, info window).
# optional: fields smaller airports often lack; a missing one shouldn't reject the whole airport
class CompleteAirportInfo(BaseModel):
    icao: str
    iata: str | None = None
    shortName: str | None = None
    fullName: str
    municipalityName: str | None = None
    location: Coordinates
    currentTime: CurrentTime
    elevation: Elevation | None = None
    country: CodeAndName
    continent: CodeAndName | None = None
    timeZone: str
    urls: AirportUrls | None = None


# ---------- Flight tracking ----------

class Coords(BaseModel):
    lat: float
    lng: float


class GeographicDetails(BaseModel):
    altitude: float
    direction: float
    aircraftCoords: Coords


class AirportCoordsBlock(BaseModel):
    completeData: CompleteAirportInfo
    fullName: str
    coords: Coords


class FullFlightCoords(BaseModel):
    srcAirport: AirportCoordsBlock
    destAirport: AirportCoordsBlock
    geography: GeographicDetails
    status: str


# ---------- Photos ----------

class Size(BaseModel):
    width: int
    height: int


class Thumbnail(BaseModel):
    src: str
    size: Size


class Photo(BaseModel):
    id: str
    thumbnail: Thumbnail
    thumbnail_large: Thumbnail      # snake_case in the API, matches the TS interface
    link: str
    photographer: str


class AircraftPhotosResponse(BaseModel):
    photos: list[Photo]


# ---------- Airline logos ----------

class AirlineLogoResponse(BaseModel):
    logo_url: str


class AirlineData(BaseModel):
    iata: str | None = None
    icao: str | None = None
    fleet: dict[str, int] | None = None
    logo_url: str                   # snake_case in the API
    name: str


# ---------- AirLabs ----------

class AirLabsFlightData(BaseModel):
    lat: float | None = None
    lng: float | None = None
    alt: float | None = None
    dir: float | None = None
    flight_iata: str | None = None
    dep_icao: str | None = None
    arr_icao: str | None = None
    status: str | None = None


class AirLabsError(BaseModel):
    message: str | None = None


class AirLabsFlightResponse(BaseModel):
    response: AirLabsFlightData | None = None
    error: AirLabsError | None = None


# ---------- Combined output ----------

class CompleteFlightData(BaseModel):
    logo: str | None = None
    flight: Flight
    type: str
    airport: AirportData