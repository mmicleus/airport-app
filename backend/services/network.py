import asyncio

import httpx
from pydantic import TypeAdapter
from config import settings

from models import AirlineData, AirportData, CompleteFlightData, Flight


# get the departure and arrival schedule for a specific airport
async def getScheduledFlights(client:httpx.AsyncClient,airportData, startingTime, endingTime):
    
    # raise exception if RAPID API KEY not found
    if (not settings.RAPID_API_KEY2):
      raise Exception("Configure RAPID_API_KEY2 to load airport schedules.")


    headers = {
        "X-RapidAPI-Key": settings.RAPID_API_KEY2,
        "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"
    }

    # the request url
    url = f"{settings.FLIGHTS_API_URL}{airportData["icao"]}/{startingTime}/{endingTime}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true"

    print(url)

    result = await client.get(url,headers=headers)

    print(result.json())
    return result.json()



AirlineDataResponse = TypeAdapter(list[AirlineData])





async def get_airline_logo(client: httpx.AsyncClient, airline_name: str) -> list[AirlineData]:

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
        return AirlineDataResponse.validate_python(response.json())
    except (httpx.HTTPError, ValueError):
        return []   # a failed lookup just means "no logo"




async def get_page_data(
    client: httpx.AsyncClient,
    flights: list[Flight],
    type: str,
    airport_data: AirportData,
) -> list[CompleteFlightData]:
    if not flights:
        return []

    # get a list of all unique airline names
    names = list({f.airline.name for f in flights})
    # for each airline name, get its logo by calling get_airline_logo
    results = await asyncio.gather(*(get_airline_logo(client, n) for n in names))

    # create a dictionary of airline_name : logo_url pairs
    logos = {name: (r[0].logo_url if r else None) for name, r in zip(names, results)}

# return a list of CompleteFlightData objects containing the logo of each airline
    return [
        CompleteFlightData(
            logo=logos[flight.airline.name],
            flight=flight,
            type=type,
            airport=airport_data,
        )
        for flight in flights
    ]
  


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