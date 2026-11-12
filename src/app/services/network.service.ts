import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, exhaustMap, forkJoin, map, of, switchMap, tap, throwError } from 'rxjs';
import { UtilityService } from './utility.service';
import {environment as env} from 'src/environments/environment';

// data

export interface AirportScheduleResponse{
  departures:Array<Flight>,
  arrivals:Array<Flight>
}

export interface CompleteFlightData{
  logo:string,
  flight:Flight,
  type:string,
  airport:AirportData,
}

export interface Flight{
  departure:TimeAndLocationData,
  arrival:TimeAndLocationData,
  number:string,
  status:string,
  codeshareStatus:string,
  isCargo:boolean,
  aircraft:Aircraft,
  airline:Airline
}

interface Airline{
  name:string,
  iata:string,
  icao:string
}

interface Aircraft{
  model:string,
  reg:string,
  modeS:string
}

interface TimeAndLocationData{
  airport:Airport,

  scheduledTimeLocal:string,
  scheduledTimeUtc:string,
  actualTimeLocal:string,
  actualTimeUtc:string,
  actualTime?:RevisedTime,
  scheduledTime:ScheduledTime,
  revisedTime:RevisedTime,

  terminal:string,
  gate:string,
  baggageBelt:string,
  quality:Array<string>
  checkInDesk:string
}

interface Airport{
  icao:string,
  iata:string,
  name:string
}

interface ScheduledTime{
  utc:string,
  local:string
}

interface RevisedTime{
  utc:string,
  local:string
}


// Photos data

export interface AicraftPhotosResponse{
  photos:Array<Photo>
}

export interface Photo{
  id:string,
  thumbnail:Thumbnail,
  thumbnail_large:Thumbnail,
  link:string,
  photographer:string
}


export interface Thumbnail{
    src:string,
    size:Size,
}

export interface Size{
  width:number,
  height:number
}

export interface AirportSuggestionsResponse{
  items:Array<AirportData>,
  searchBy:string
}

export interface AirportData{
  countryCode:string,
  iata:string,
  icao:string,
  localCode:string,
  location:Coordinates,
  municipalityName:string,
  name:string,
  shortName:string
}


export interface CompleteAirportInfo{
  icao:string,
  iata:string,
  shortName:string,
  fullName:string,
  municipalityName:string,
  location:Coordinates,
  currentTime:{
    time:{
      utc:string,
      local:string
    },
    timeZoneId:string
  },
  elevation:{
    feet:number,
    km:number,
    meter:number,
    mile:number,
    nm:number
  }
  country:{
    code:string,
    name:string
  },
  continent:{
    code:string,
    name:string
  },
  timeZone:string,
  urls:{
    webSite:string,
    wikipedia:string
    // twitter:"http://twitter.com/AirportDme"
    googleMaps:string,
    flightRadar:string
  }
}

export interface Coordinates{
  lat:number,
  lon:number
}

export interface FullFlightCoords{
  srcAirport:{
    completeData:CompleteAirportInfo
    fullName:string,
    coords:Coords
  },
  destAirport:{
    completeData:CompleteAirportInfo
    fullName:string,
    coords:Coords
  },
  geography:GeographicDetails,
  status:string,
}

export interface Coords{
  lat:number,
  lng:number
}

export interface GeographicDetails{
  altitude:number,
  direction:number,
  aircraftCoords:Coords
}



export type AirlineDataResponse = Array<AirlineData>;

export interface AirlineData{
  iata:string,
  icao:string,
  fleet:{
    [key:string]:number
  },
  logo_url:string,
  name:string
}

interface AirLabsFlightData {
  lat?: number;
  lng?: number;
  alt?: number;
  dir?: number;
  flight_iata?: string;
  dep_icao?: string;
  arr_icao?: string;
  status?: string;
}

interface AirLabsFlightResponse {
  response?: AirLabsFlightData;
  error?: {
    message?: string;
  };
}


@Injectable({
  providedIn: 'root'
})
export class NetworkService {

  constructor(private http:HttpClient,private utility:UtilityService) { }

  responseArrivals!:AirportScheduleResponse;
  responseDepartures!:AirportScheduleResponse;

  isLiveTrackingEnabled():boolean {
    return Boolean(env.AIRLABS_API_KEY);
  }




  getScheduledFlights(airportData:AirportData, startingTime:string, endingTime:string):Observable<AirportScheduleResponse>{
    if (!env.RAPID_API_KEY2) {
      return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to load airport schedules.'));
    }

    let url = `${env.FLIGHTS_API_URL}${airportData.icao}/${startingTime}/${endingTime}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true`;
    console.log("New Url:" + url);

    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
    'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});
    
    return this.http.get<AirportScheduleResponse>(url,{headers:headerParams})
  }


  getPageData(flights:Array<Flight>,type:string,airportData:AirportData):Observable<Array<CompleteFlightData>>{

    console.log("get page data arguments")
    console.log(flights)
    console.log(type)
    console.log(airportData)



    if(flights.length === 0) return of([]);

    return forkJoin(flights.map( (flight) => this.getAirlineLogo(flight.airline.name) )).pipe(map( (response:Array<AirlineDataResponse>) => {

      return response.map((airline,index) => {

        return {
          logo:airline[0]?.logo_url,
          flight:flights[index],
          type:type,
          airport:airportData,
        }
      } )
    }))
  }



  updateTrackedFlights(arrivals:Array<Flight>,departures:Array<Flight>,airportData:AirportData){
      return forkJoin(
        this.getPageData(arrivals,"Arrival",airportData),
        this.getPageData(departures,"Departure",airportData)
        )
}


updateTrackedArrivals(arrivals:Array<Flight>,airportData:AirportData){

  return this.getPageData(arrivals,"Arrival",airportData)
    
}


updateTrackedDepartures(departures:Array<Flight>,airportData:AirportData){
 
  return this.getPageData(departures,"Departure",airportData)
}


  getDepartures(count:number,airportData:AirportData):Observable<Array<CompleteFlightData>>{
    let url = `${env.FLIGHTS_API_URL}${airportData.icao}/${this.utility.getTodayDate("10:00")}/${this.utility.getTodayDate("20:00")}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true`;

    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY1,
                                        'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});
    

    return this.http.get<AirportScheduleResponse>(url,{headers:headerParams}).pipe(tap((data:AirportScheduleResponse) => {this.responseDepartures = data}),exhaustMap((data:AirportScheduleResponse) => forkJoin<Array<AirlineDataResponse>>(data.departures.slice(0,Math.min(count,data.departures.length - 1)).map((flight:Flight) => this.getAirlineLogo(flight.airline.name))).pipe(map((logos:Array<AirlineDataResponse>) => 

      logos.map((logo:AirlineDataResponse,index:number)=> {
        return {
          logo:  logo[0]?.logo_url,
          flight:this.responseDepartures.departures[index],
          type:"Departure",
          airport:airportData
        }
      })
    ))  ))
  }



  getAirlineLogo(name:string):Observable<AirlineDataResponse>{

    if (!env.RAPID_API_KEY1) {
      return throwError(() => new Error('Configure RAPID_API_KEY1 in src/environments/environment.ts to load airline logos.'));
    }

    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY1,
                                        'X-RapidAPI-Host': 'airlines-by-api-ninjas.p.rapidapi.com'});


    return this.http.get<AirlineDataResponse>(env.AIRLINES_API_URL,{headers:headerParams,params:new HttpParams().set('name',name)});
  }

  
  getAirportSuggestions(airportName:string):Observable<AirportSuggestionsResponse>{

    if (!env.RAPID_API_KEY2) {
      return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to search airports.'));
    }

    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
                                        'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});

    return this.http.get<AirportSuggestionsResponse>(env.AIRPORT_SUGGESTIONS_API_URL,{headers:headerParams,params:new HttpParams().set('q',airportName).set('limit',5)});
  }

  getFlightData(iata:string):Observable<FullFlightCoords>{
    if (!this.isLiveTrackingEnabled()) {
      return throwError(() => new Error('Configure AIRLABS_API_KEY in src/environments/environment.ts to track aircraft.'));
    }

    const params = new HttpParams()
      .set('flight_iata', iata.replace(/\s+/g, ''))
      .set('api_key', env.AIRLABS_API_KEY);

    return this.http.get<AirLabsFlightResponse>(env.AIRLABS_API_URL, {params}).pipe(
      switchMap(({response, error}) => {
        if (error) {
          return throwError(() => new Error(error.message || `AirLabs could not find flight ${iata}.`));
        }

        const flight = response;
        const latitude = flight?.lat;
        const longitude = flight?.lng;
        if (!flight?.dep_icao || !flight.arr_icao ||
          typeof latitude !== 'number' || !Number.isFinite(latitude) ||
          typeof longitude !== 'number' || !Number.isFinite(longitude)) {
          return throwError(() => new Error(`AirLabs has no live position for flight ${iata}.`));
        }

        return forkJoin([
          this.getAirportData(flight.dep_icao),
          this.getAirportData(flight.arr_icao)
        ]).pipe(map(([source, destination]) => {
          if (!source.location || !destination.location ||
            !Number.isFinite(source.location.lat) || !Number.isFinite(source.location.lon) ||
            !Number.isFinite(destination.location.lat) || !Number.isFinite(destination.location.lon)) {
            throw new Error(`Airport coordinates are missing for flight ${iata}`);
          }

       return {
         srcAirport: {
           completeData: source,
           fullName: source.fullName,
           coords: {
             lat: source.location.lat,
             lng: source.location.lon
           }
         },
         destAirport: {
           completeData: destination,
           fullName: destination.fullName,
           coords: {
             lat: destination.location.lat,
             lng: destination.location.lon
           }
         },
         geography: {
           altitude: flight.alt ?? 0,
           direction: flight.dir ?? 0,
           aircraftCoords: {
             lat: latitude,
             lng: longitude
           }
         },
         status: flight.status ?? 'Unknown'
       };
        }))
      })
    );
  }


  getAirportData(icao:string):Observable<CompleteAirportInfo>{
    if (!env.RAPID_API_KEY2) {
      return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to load airport details.'));
    }


    const url = `${env.AIRPORT_API_URL}/${icao}`


    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
                                        'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});

    return this.http.get<CompleteAirportInfo>(url,{headers:headerParams,params:new HttpParams().set('withTime','true')});
  }


  getCompleteAirportData(icao:string):Observable<CompleteAirportInfo>{
    if (!env.RAPID_API_KEY2) {
      return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to load airport details.'));
    }

    const url = `${env.AIRPORT_API_URL}/${icao}`


    let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
                                        'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});

    return this.http.get<CompleteAirportInfo>(url,{headers:headerParams,params:new HttpParams().set('withTime','true')});
  }

}
