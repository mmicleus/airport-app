import { Injectable } from '@angular/core';
import { UtilityService } from '../services/utility.service';
import { CompleteFlightData,Flight } from '../services/network.service';

export interface TrackingAvailability {
  enabled:boolean,
  // shown as the Track button's tooltip
  reason:string
}

// arrivals: tracking is enabled for every status except these (and a missing status)
const ARRIVAL_NO_TRACKING_STATUSES = ['Arrived', 'Canceled', 'CanceledUncertain', 'Unknown'];
// departures: tracking is enabled only for this status
const DEPARTURE_TRACKING_STATUS = 'Departed';

// status colours grouped by meaning; every text colour is at least 4.5:1 on white and on its background
interface StatusColors { color:string, background:string }
const NEUTRAL_STATUS:StatusColors  = { color:'#5f6670', background:'#eef0f2' };  // scheduled
const AT_AIRPORT:StatusColors      = { color:'#006aa3', background:'#e6f6fd' };  // action at the airport now
const LAST_CALL:StatusColors       = { color:'#a15c00', background:'#fff4e0' };
const AIRBORNE:StatusColors        = { color:'#5b3fc4', background:'#f0ecfd' };
const COMPLETED:StatusColors       = { color:'#1e7e34', background:'#e7f5ea' };
const DELAYED:StatusColors         = { color:'#ad4b00', background:'#fff0e5' };
const PROBLEM:StatusColors         = { color:'#c62828', background:'#fdecec' };

const STATUS_COLORS:Record<string, StatusColors> = {
  Expected: NEUTRAL_STATUS,
  Unknown: NEUTRAL_STATUS,
  CheckIn: AT_AIRPORT,
  Boarding: AT_AIRPORT,
  GateClosed: LAST_CALL,
  Departed: COMPLETED,  // departures: done from this airport's point of view, like Arrived
  EnRoute: AIRBORNE,
  Approaching: AIRBORNE,
  Arrived: COMPLETED,
  Delayed: DELAYED,
  Canceled: PROBLEM,
  CanceledUncertain: PROBLEM,
  Diverted: PROBLEM,
};

@Injectable({
  providedIn: 'root'
})
export class LandingPageUtilityService {

  constructor(private utility:UtilityService) { }


  getMatchingFlights(term:string, flights:Array<CompleteFlightData>){
    return flights.filter((flightData) => {
      let flightNo = flightData.flight.number.toLowerCase();
      let airportName = flightData.type === "Arrival" ? flightData.flight.departure.airport.name : flightData.flight.arrival.airport.name;
      airportName = airportName.toLowerCase();
      term = term.toLowerCase();


      return flightNo.includes(term) || flightNo.split(" ").join('').includes(term) || airportName.startsWith(term);

    })
  }



  getStatusMessage(arrival:CompleteFlightData){
    let status = arrival.flight.status;
    let flightType = arrival.type;

    if(flightType === 'Arrival'){

      switch(status){
        case "Arrived": {
          const actualTime = this.utility.extractTime(arrival.flight.arrival.actualTime?.local ?? arrival.flight.arrival.actualTimeLocal);
          return actualTime === 'Time unavailable' ? 'Arrived' : `Arrived ${actualTime}`;
        }
        break;
        case "Expected":
          return `Estimated ${this.utility.extractTime(arrival.flight.arrival.scheduledTime?.local ?? arrival.flight.arrival.scheduledTimeLocal)}`
        break;
        case "Delayed":
          return this.getDelayedMessage(arrival.flight.arrival.revisedTime?.local);
        break;
        case "Canceled":
          return `Canceled`
        break;
        case "Approaching":
          return `Approaching`
        break;
        case "EnRoute":
          return `En Route`
        case "Diverted":
          return `Diverted`
        default:
          return `Unknown`;
      }
    }
    else if(flightType === 'Departure'){
      switch(status){
        case "Departed": {
          const actualTime = this.utility.extractTime(arrival.flight.departure.actualTime?.local ?? arrival.flight.departure.actualTimeLocal);
          return actualTime === 'Time unavailable' ? 'Departed' : `Departed ${actualTime}`;
        }
        break;
        case "CheckIn":
          return `Check-in`
        case "Boarding":
          return `Boarding`
        break;
        case "GateClosed":
          return `Gate Closed`
        break;
        case "Expected":
          return `Expected ${this.utility.extractTime(arrival.flight.departure.scheduledTime?.local ?? arrival.flight.departure.scheduledTimeLocal)}`
        break;
        case "Delayed":
          return this.getDelayedMessage(arrival.flight.departure.revisedTime?.local);
        break;
        case "Canceled":
          return `Canceled`
        break;
        case "EnRoute":
          return `En Route`
        case "Diverted":
          return `Diverted`
        default:
          return `Unknown`;
      }
    }




    return "Unknown";
  }


  // getCardStatusMessage(arrival:CompleteFlightData){
  //   let status = arrival.flight.status;
  //   let flightType = arrival.type;

  //   if(flightType === 'Arrival'){

  //     switch(status){
  //       case "Arrived":
  //         return `Arrived`
  //       break;
  //       case "Expected":
  //         return `Estimated`
  //       break;
  //       case "Delayed":
  //         return `Delayed`
  //       break;
  //       case "Canceled":
  //         return `Canceled`
  //       break;
  //       case "Approaching":
  //         return `Approaching`
  //       break;
  //       default:
  //         return `Unknown`;
  //     }
  //   }
  //   else if(flightType === 'Departure'){
  //     switch(status){
  //       case "Departed":
  //         return `Departed`
  //       break;
  //       case "Boarding":
  //         return `Boarding`
  //       break;
  //       case "GateClosed":
  //         return `Gate Closed`
  //       break;
  //       case "Expected":
  //         return `Expected`
  //       break;
  //       case "Delayed":
  //         return `Delayed`
  //       break;
  //       case "Canceled":
  //         return `Canceled`
  //       break;
  //       default:
  //         return `Unknown`;
  //     }
  //   }

  //   return "Unknown";
  // }

  getColorByStatus(status:string):string{
    return (STATUS_COLORS[status] ?? NEUTRAL_STATUS).color;
  }


  // text colour plus a pale tint of it, shown as a pill behind the status text
  getStylesByStatus(arrival:CompleteFlightData){
      const colors = STATUS_COLORS[arrival.flight.status] ?? NEUTRAL_STATUS;

      return {color:colors.color, backgroundColor:colors.background}
  }

  getSchTimeStyles(completeFlight:CompleteFlightData){
    let status = completeFlight.flight.status;

    switch(status){
      case "Delayed":
      case "Canceled":
        return {color:"#B6B9BF",textDecoration:"line-through"}
      break;
      default:
        return {color:"#41454D",textDecoration:"none"}
    }

  }

  getSchTime(completeFlight:CompleteFlightData){
    return completeFlight.type === "Arrival" ? completeFlight.flight.arrival.scheduledTime.local : completeFlight.flight.departure.scheduledTime.local;
  }

  getAirport(completeFlight:CompleteFlightData){
    return completeFlight.type === "Arrival" ? completeFlight.flight.departure.airport?.name : completeFlight.flight.arrival.airport?.name;
  }

  // the new (revised) time of a delayed flight, or null when AeroDataBox didn't send one
  getDelayTime(completeFlight:CompleteFlightData):string | null{
    const movement = completeFlight.type === "Arrival" ? completeFlight.flight.arrival : completeFlight.flight.departure;
    return movement.revisedTime?.local || null;
  }

  // Live positions (AirLabs) only exist while the aircraft is airborne, so tracking is enabled only for airborne statuses.
  // Decided by the flight status alone; the tracking page still shows an error if AirLabs has no position.
  //   Arrivals:   enabled unless Arrived, Canceled, CanceledUncertain, Unknown or missing,
  //               and unless the flight is known not to have left its origin yet
  //               (arrivals stay Expected/Delayed while in the air, so their status can't tell)
  //   Departures: enabled only when Departed
  getTrackingAvailability(completeFlight:CompleteFlightData):TrackingAvailability{
    // a codeshare is a number sold on another airline's flight; live tracking only knows the operating flight's number
    if (completeFlight.flight.codeshareStatus === 'IsCodeshared') {
      return { enabled:false, reason:'Tracking not available for this flight' };
    }

    const status = completeFlight.flight.status;

    if (completeFlight.type === 'Arrival') {
      if (!status || ARRIVAL_NO_TRACKING_STATUSES.includes(status)) {
        return { enabled:false, reason:this.getNoTrackingReason(status) };
      }
      if (this.hasNotDepartedYet(completeFlight.flight)) {
        return { enabled:false, reason:'Not departed yet' };
      }
      return { enabled:true, reason:'Track flight' };
    }

    if (status === DEPARTURE_TRACKING_STATUS) {
      return { enabled:true, reason:'Track flight' };
    }

    return { enabled:false, reason:this.getNoTrackingReason(status) };
  }

  // for an arrival: true only when its departure time at the origin is known and still ahead.
  // A takeoff (runway) time means it has left; with no departure time at all we can't tell, so it stays trackable
  private hasNotDepartedYet(flight:Flight):boolean{
    if (flight.status === 'Approaching') return false;

    const departure = flight.departure;
    if (departure?.runwayTime?.utc) return false;

    const departureTime = this.parseUtc(departure?.revisedTime?.utc ?? departure?.scheduledTime?.utc);
    return departureTime !== null && departureTime.getTime() > Date.now();
  }

  // AeroDataBox writes "2026-12-09 03:17Z"; the space doesn't parse in every browser
  private parseUtc(value:string | null | undefined):Date | null{
    if (!value) return null;
    const date = new Date(value.replace(' ', 'T'));
    return Number.isNaN(date.getTime()) ? null : date;
  }

  // tooltip for a disabled Track button
  private getNoTrackingReason(status:string | null | undefined):string{
    switch (status) {
      case 'Canceled':
      case 'CanceledUncertain':
        return 'Flight canceled';
      case 'Arrived':
        return 'Flight has landed';
      case 'Unknown':
      case null:
      case undefined:
      case '':
        return 'Flight status unknown';
      default:
        // departures that haven't left yet (Expected, Delayed, CheckIn, Boarding, GateClosed, ...)
        return 'Tracking available after departure';
    }
  }

  // "Delayed 14:35", or just "Delayed" when the revised time is unknown
  private getDelayedMessage(revisedTime:string | null | undefined):string{
    const time = this.utility.extractTime(revisedTime);
    return time === 'Time unavailable' ? 'Delayed' : `Delayed ${time}`;
  }


  prependZero(nr:number){
    return nr > 9 ? nr :  "0" + nr.toString();
  }


  getHourAsString(hour:number){
    return `${this.prependZero(hour)}:00`
  }

  getDate(hour:number){
      if(hour >= 24){
        hour = hour - 24;
        return this.utility.getTomorrowDate(this.getHourAsString(hour))
      }
      else if(hour < 0){
        hour = 24 + hour;
        return this.utility.getYesterdayDate(this.getHourAsString(hour));
      }
      else{
        return this.utility.getTodayDate(this.getHourAsString(hour));
      }
  }


  getDate2(hour:number){
    if(hour >= 24){
      hour = hour - 24;
      return this.utility.getTomorrowDateUTC(this.getHourAsString(hour))
    }
    else if(hour < 0){
      hour = 24 + hour;
      return this.utility.getYesterdayDateUTC(this.getHourAsString(hour));
    }
    else{
      return this.utility.getTodayDateUTC(this.getHourAsString(hour));
    }
}


  getAirportHour(airportTime:string){
    let aux:string;

    console.log(airportTime)

      // if(airportTime.includes("+"))  aux = airportTime.slice(airportTime.indexOf("+"),airportTime.indexOf("+") + 3)
      // else aux = airportTime.slice(airportTime.indexOf("-"),airportTime.indexOf("-") + 3);

      aux = airportTime.slice(-6,-3);
      

      console.log("aux" + aux)
      let utcOffset = parseInt(aux);

      console.log("utc offset" + utcOffset);

      let airportHour = new Date().getUTCHours() + utcOffset;

      console.log("airport hour" + airportHour);

      return airportHour;
  }



  computeTimeframe(airportTime:string){

    let currentHour = this.getAirportHour(airportTime)

    console.log("airportTime" + airportTime)

    console.log(currentHour);


    let startingHour = currentHour - 1;

    let endingHour = currentHour + 10;

    let startingTime = this.getDate2(startingHour)

    let EndingTime = this.getDate2(endingHour)


      return {
                startingTime:startingTime,
                endingTime:EndingTime
             }
  }

  compareArrivalFlights(f1:Flight,f2:Flight){
    const f1Arrived = f1.status.toLowerCase() === "arrived";
    const f2Arrived = f2.status.toLowerCase() === "arrived";

    if(f1Arrived !== f2Arrived){
      return f1Arrived ? -1 : 1;
    }

    let time1:string | undefined;
    let time2:string | undefined;


  switch(f1.status){
    case "Arrived":
      time1 = f1.arrival.actualTime?.local ?? f1.arrival.actualTimeLocal;
    break;
    case "Expected":
    case "Approaching":
    case "Canceled":
      time1 = f1.arrival.scheduledTime?.local ?? f1.arrival.scheduledTimeLocal;
    break;
    case "Delayed":
      time1 = f1.arrival.revisedTime?.local ?? f1.arrival.scheduledTime?.local ?? f1.arrival.scheduledTimeLocal;
    break;
    default:
      time1 = f1.arrival.scheduledTime?.local ?? f1.arrival.scheduledTimeLocal;
  }


  switch(f2.status){
    case "Arrived":
      time2 = f2.arrival.actualTime?.local ?? f2.arrival.actualTimeLocal;
    break;
    case "Expected":
    case "Approaching":
    case "Canceled":
      time2 = f2.arrival.scheduledTime?.local ?? f2.arrival.scheduledTimeLocal;
    break;
    case "Delayed":
      time2 = f2.arrival.revisedTime?.local ?? f2.arrival.scheduledTime?.local ?? f2.arrival.scheduledTimeLocal;
    break;
    default:
      time2 = f2.arrival.scheduledTime?.local ?? f2.arrival.scheduledTimeLocal;
  }

      return this.compareFlightTimes(time1, time2);
  }

  compareDepartureFlights(f1:Flight,f2:Flight){
    const f1Departed = f1.status.toLowerCase() === "departed";
    const f2Departed = f2.status.toLowerCase() === "departed";

    if(f1Departed !== f2Departed){
      return f1Departed ? -1 : 1;
    }

    let time1:string | undefined;
    let time2:string | undefined;


  switch(f1.status){
    case "Departed":
      time1 = f1.departure.actualTime?.local ?? f1.departure.actualTimeLocal;
    break;
    case "Expected":
    case "Boarding":
    case "GateClosed":
    case "Canceled":
      time1 = f1.departure.scheduledTime?.local ?? f1.departure.scheduledTimeLocal;
    break;
    case "Delayed":
      time1 = f1.departure.revisedTime?.local ?? f1.departure.scheduledTime?.local ?? f1.departure.scheduledTimeLocal;
    break;
    default:
      time1 = f1.departure.scheduledTime?.local ?? f1.departure.scheduledTimeLocal;
  }



  switch(f2.status){
    case "Departed":
      time2 = f2.departure.actualTime?.local ?? f2.departure.actualTimeLocal;
    break;
    case "Expected":
    case "Boarding":
    case "GateClosed":
    case "Canceled":
      time2 = f2.departure.scheduledTime?.local ?? f2.departure.scheduledTimeLocal;
    break;
    case "Delayed":
      time2 = f2.departure.revisedTime?.local ?? f2.departure.scheduledTime?.local ?? f2.departure.scheduledTimeLocal;
    break;
    default:
      time2 = f2.departure.scheduledTime?.local ?? f2.departure.scheduledTimeLocal;
  }

      return this.compareFlightTimes(time1, time2);
  }

  private compareFlightTimes(time1:string | undefined, time2:string | undefined):number {
    const timestamp1 = this.parseFlightTimestamp(time1);
    const timestamp2 = this.parseFlightTimestamp(time2);

    if(timestamp1 === null) return timestamp2 === null ? 0 : 1;
    if(timestamp2 === null) return -1;
    return timestamp1 - timestamp2;
  }

  private parseFlightTimestamp(time:string | undefined):number | null {
    if(!time) return null;

    const normalizedTime = time.replace(/^(\d{4}-\d{2}-\d{2})\s+/, '$1T');
    const timestamp = Date.parse(normalizedTime);
    return Number.isNaN(timestamp) ? null : timestamp;
  }


  orderScheduleByTime(schedule:Array<Flight>,type:string){
      if(type === "Arrivals"){
        schedule.sort(this.compareArrivalFlights.bind(this))
      }
      else{
        schedule.sort(this.compareDepartureFlights.bind(this))
      }
  }


}
