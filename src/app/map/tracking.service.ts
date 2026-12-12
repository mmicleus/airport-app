 import { Injectable } from '@angular/core';
import { CompleteFlightData } from '../services/network.service';
import { CompleteData } from './map.component';
import {Subject} from 'rxjs'


@Injectable({
  providedIn: 'root'
})
export class TrackingService {

  constructor() { 

  }
  
  trackedFlightsUpdated:Subject<Array<CompleteData>> = new Subject<Array<CompleteData>>

  // selectedFlightsUpdated:Subject<Array<CompleteData>> = new Subject<Array<CompleteData>>();

  trackedFlights:Array<CompleteFlightData> = [];

  addTrackedFlight(flight:CompleteFlightData){
    if(this.trackedFlights.some((trackedFlight) => trackedFlight.flight.number === flight.flight.number)){
      return;
    }

    this.trackedFlights.push(flight);
  }

  getTrackedFlights():Array<CompleteFlightData>{
    return [...this.trackedFlights]
  }


  onTrackedFlightsUpdated(trackedFlights:Array<CompleteData>){
    this.trackedFlightsUpdated.next([...trackedFlights])
  }

  deleteTrackedFlight(index:number){
    let newArray = [];

    for(let i = 0;i < this.trackedFlights.length;i++){
      if(i!==index) newArray.push(this.trackedFlights[i])

    }

    this.trackedFlights = newArray;
  }

  removeTrackedFlight(flightNr:string){
      let trackedFlight = this.trackedFlights.find((flight) => flight.flight.number === flightNr)

      if(!trackedFlight) return;

      this.deleteTrackedFlight(this.trackedFlights.indexOf(trackedFlight));
      // a flight tracked again later gets its alerts again
      this.clearShownAlerts(flightNr);

      // this.trackedFlights.splice(this.trackedFlights.indexOf(trackedFlight),1)
  }


  // tracking alerts already shown, per flight number. Kept here rather than in the map component,
  // which is recreated on every visit, so an alert appears once and doesn't return after it's dismissed.
  private shownAlerts = new Map<string, Set<string>>();

  wasAlertShown(flightNr:string, message:string):boolean{
    return this.shownAlerts.get(flightNr)?.has(message) ?? false;
  }

  markAlertShown(flightNr:string, message:string){
    let messages = this.shownAlerts.get(flightNr);
    if(!messages){
      messages = new Set<string>();
      this.shownAlerts.set(flightNr, messages);
    }
    messages.add(message);
  }

  // once live data arrives (or the flight is removed), its earlier alerts may be shown again if the problem returns
  clearShownAlerts(flightNr:string){
    this.shownAlerts.delete(flightNr);
  }



 
}
