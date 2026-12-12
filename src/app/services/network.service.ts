import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, catchError, exhaustMap, forkJoin, map, of, retry, shareReplay, switchMap, tap, throwError, timer } from 'rxjs';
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
  aircraft:Aircraft | null,
  airline:Airline
}

interface Airline{
  name:string,
  iata:string | null,
  icao:string | null
}

interface Aircraft{
  model:string | null,
  reg:string | null,
  modeS:string | null
}

interface TimeAndLocationData{
  airport:Airport,

  scheduledTimeLocal:string,
  scheduledTimeUtc:string,
  actualTimeLocal:string,
  actualTimeUtc:string,
  actualTime?:RevisedTime,
  scheduledTime:ScheduledTime,
  revisedTime?:RevisedTime | null,
  // actual takeoff (departure side) or landing (arrival side) time, once known
  runwayTime?:RevisedTime | null,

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
  localCode?:string | null,
  location:Coordinates,
  municipalityName:string,
  name:string,
  shortName:string
}


export interface CompleteAirportInfo{
  icao:string,
  iata:string | null,
  shortName:string | null,
  fullName:string,
  municipalityName:string | null,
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
  } | null,
  country:{
    code:string,
    name:string
  },
  continent:{
    code:string,
    name:string
  } | null,
  timeZone:string,
  urls:{
    webSite:string | null,
    wikipedia:string | null
    // twitter:"http://twitter.com/AirportDme"
    googleMaps:string | null,
    flightRadar:string | null
  } | null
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



export interface AirlineLogoResponse{
  logo_url:string,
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

export interface BackendStatus {
  demo:boolean;
  liveAvailable?:boolean;
  demoAvailable?:boolean;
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
    return true
    // return Boolean(env.AIRLABS_API_KEY);
  }

// done

  getScheduledFlights(airportData:AirportData, startingTime:string, endingTime:string):Observable<AirportScheduleResponse>{
    // if (!env.RAPID_API_KEY2) {
    //   return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to load airport schedules.'));
    // }


 

    // let full_url = `http://127.0.0.1:8000/airports/${airportData.icao}/schedule`

    let full_url = `${env.apiUrl}/airports/${airportData.icao}/schedule`

    let params = new HttpParams().set('start',startingTime).set('end',endingTime)

    // let full_url = `${env.FLIGHTS_API_URL}${airportData.icao}/${startingTime}/${endingTime}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true`;

    // let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
    // 'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});
    
    return this.http.get<AirportScheduleResponse>(full_url,{params})
  }

// done
  getPageData(flights:Array<Flight>,type:string,airportData:AirportData):Observable<Array<CompleteFlightData>>{

    console.log("get page data arguments")
    console.log(flights)
    console.log(type)
    console.log(airportData)


    if(flights.length === 0) return of([]);

    

    // a logo is optional: one failed or impossible lookup must not fail the whole page
    const noLogo:AirlineLogoResponse = {logo_url:''};
    const logoRequests = flights.map((flight) => {
      const name = flight.airline?.name?.trim();
      if(!name) return of(noLogo);
      return this.getAirlineLogo(name).pipe(catchError(() => of(noLogo)));
    });

    return forkJoin(logoRequests).pipe(map((response:AirlineLogoResponse[]) => {

      return response.map((airline,index) => {

        return {
          logo:airline.logo_url,
          flight:flights[index],
          type:type,
          airport:airportData,
        }
      } )
    }))
  }



  // getDepartures(count:number,airportData:AirportData):Observable<Array<CompleteFlightData>>{
  //   let url = `${env.FLIGHTS_API_URL}${airportData.icao}/${this.utility.getTodayDate("10:00")}/${this.utility.getTodayDate("20:00")}?withLeg=true&withCancelled=true&withCodeshared=true&withCargo=true&withPrivate=true&withLocation=true`;

  //   let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY1,
  //                                       'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});
    

  //   return this.http.get<AirportScheduleResponse>(url,{headers:headerParams}).pipe(tap((data:AirportScheduleResponse) => {this.responseDepartures = data}),exhaustMap((data:AirportScheduleResponse) => forkJoin(data.departures.slice(0,Math.min(count,data.departures.length - 1)).map((flight:Flight) => this.getAirlineLogo(flight.airline.name))).pipe(map((logos:AirlineLogoResponse[]) => 

  //     logos.map((logo:AirlineLogoResponse,index:number)=> {
  //       return {
  //         logo:  logo.logo_url,
  //         flight:this.responseDepartures.departures[index],
  //         type:"Departure",
  //         airport:airportData
  //       }
  //     })
  //   ))  ))
  // }








// done
  getAirlineLogo(name:string):Observable<AirlineLogoResponse>{

    // if (!env.RAPID_API_KEY1) {
    //   return throwError(() => new Error('Configure RAPID_API_KEY1 in src/environments/environment.ts to load airline logos.'));
    // }

    // let url = `http://127.0.0.1:8000/airlines/${encodeURIComponent(name)}/logo`

    let url = `${env.apiUrl}/airlines/${encodeURIComponent(name)}/logo`

    // let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY1,
    //                                     'X-RapidAPI-Host': 'airlines-by-api-ninjas.p.rapidapi.com'});


    return this.http.get<AirlineLogoResponse>(url);
  }



    getAirportSuggestions(airportName:string):Observable<AirportSuggestionsResponse>{


      let url = `${env.apiUrl}/airports/suggestions`
      // let url = `http://127.0.0.1:8000/airports/suggestions`



    return this.http.get<AirportSuggestionsResponse>(url,{params:new HttpParams().set('name',airportName)});
  }

  
  // getAirportSuggestions(airportName:string):Observable<AirportSuggestionsResponse>{

  //   if (!env.RAPID_API_KEY2) {
  //     return throwError(() => new Error('Configure RAPID_API_KEY2 in src/environments/environment.ts to search airports.'));
  //   }

  //   let headerParams = new HttpHeaders({'X-RapidAPI-Key': env.RAPID_API_KEY2,
  //                                       'X-RapidAPI-Host': 'aerodatabox.p.rapidapi.com'});

  //   return this.http.get<AirportSuggestionsResponse>(env.AIRPORT_SUGGESTIONS_API_URL,{headers:headerParams,params:new HttpParams().set('q',airportName).set('limit',5)});
  // }

  getFlightData(iata:string):Observable<FullFlightCoords>{

    let url = `${env.apiUrl}/flights/${iata.replace(/\s+/g, '')}`


    return this.http.get<AirLabsFlightResponse>(url).pipe(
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
          this.getRouteAirportData(flight.dep_icao),
          this.getRouteAirportData(flight.arr_icao)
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


  // the mode this visitor is served in (demo = recorded sample data) and the modes the server offers.
  // Fetched once per app start (switching modes reloads the app); an unreachable or older backend counts as live.
  private status$?:Observable<BackendStatus>;

  getStatus():Observable<BackendStatus>{
    if(!this.status$){
      this.status$ = this.http.get<BackendStatus>(`${env.apiUrl}/status`).pipe(
        catchError(() => of({demo:false})),
        shareReplay(1)
      );
    }
    return this.status$;
  }


  getAirportData(icao:string):Observable<CompleteAirportInfo>{

    const url = `${env.apiUrl}/airports/${icao}`


    return this.http.get<CompleteAirportInfo>(url);
  }


  // airport lookups for the tracking map, shared per ICAO. Several tracked flights often use the same airport,
  // and loading them all at once used to send a burst of identical requests that the provider rate-limited (429).
  // Not for the landing page: it needs a fresh currentTime, and this keeps the first response.
  private routeAirports = new Map<string, Observable<CompleteAirportInfo>>();

  getRouteAirportData(icao:string):Observable<CompleteAirportInfo>{
    const key = icao.trim().toUpperCase();

    let request = this.routeAirports.get(key);
    if(!request){
      request = this.getAirportData(key).pipe(
        // retry rate limits (429), network/CORS failures (0) and server errors, waiting a little longer each time
        retry({
          count: 2,
          delay: (err, attempt) => {
            const status = err?.status;
            if(status === 429 || status === 0 || status >= 500) return timer(1000 * attempt);
            return throwError(() => err);
          }
        }),
        // forget a failed lookup, so the next refresh asks again
        catchError((err) => {
          this.routeAirports.delete(key);
          return throwError(() => err);
        }),
        shareReplay(1)
      );
      this.routeAirports.set(key, request);
    }

    return request;
  }
}
