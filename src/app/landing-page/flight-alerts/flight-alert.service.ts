import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';
import { CompleteFlightData, Flight } from 'src/app/services/network.service';
import { AlertKind, FlightType, WatchState, baseline, diff, flightKey, isFinished } from './flight-alert-rules';

export interface FlightAlert {
  id:number,
  kind:AlertKind,
  flightNumber:string,
  title:string,
  detail:string,
  receivedAt:Date,
}

const MAX_ALERTS_SHOWN = 5;

// Main-page alerts: flights watched with the bell button are compared on every schedule refresh,
// and changes (departed, landing soon, landed, delayed, canceled, diverted) become in-page alerts.
// Watched flights are kept in memory only, so a page reload clears them.
@Injectable({
  providedIn: 'root'
})
export class FlightAlertService {

  private watched = new Map<string, WatchState>();
  private alertsSubject = new BehaviorSubject<FlightAlert[]>([]);
  readonly alerts$ = this.alertsSubject.asObservable();
  private nextId = 1;

  isWatched(flightData:CompleteFlightData):boolean {
    return this.watched.has(flightKey(this.typeOf(flightData), flightData.flight));
  }

  // the bell is offered only while something can still happen
  canWatch(flightData:CompleteFlightData):boolean {
    return !isFinished(this.typeOf(flightData), flightData.flight);
  }

  toggle(flightData:CompleteFlightData):void {
    const type = this.typeOf(flightData);
    const key = flightKey(type, flightData.flight);
    if (this.watched.has(key)) {
      this.watched.delete(key);
    } else if (this.canWatch(flightData)) {
      // the current state is the baseline: watching a flight that's already delayed doesn't alert at once
      this.watched.set(key, baseline(type, flightData.flight));
    }
  }

  // called with every schedule the main page receives; flights not in it are left as they are
  check(arrivals:Array<Flight>, departures:Array<Flight>):void {
    if (this.watched.size === 0) return;

    const found:FlightAlert[] = [];
    const lists:Array<[FlightType, Array<Flight>]> = [['Arrival', arrivals ?? []], ['Departure', departures ?? []]];

    for (const [type, flights] of lists) {
      for (const flight of flights) {
        const key = flightKey(type, flight);
        const previous = this.watched.get(key);
        if (!previous) continue;

        const { events, next } = diff(previous, flight);
        events.forEach(event => found.push({
          id: this.nextId++,
          kind: event.kind,
          flightNumber: flight.number,
          title: event.title,
          detail: event.detail,
          receivedAt: new Date(),
        }));

        if (isFinished(type, flight)) this.watched.delete(key);
        else this.watched.set(key, next);
      }
    }

    if (found.length) {
      // newest first, keeping only the most recent few
      this.alertsSubject.next([...found.reverse(), ...this.alertsSubject.value].slice(0, MAX_ALERTS_SHOWN));
    }
  }

  dismiss(id:number):void {
    this.alertsSubject.next(this.alertsSubject.value.filter(alert => alert.id !== id));
  }

  dismissAll():void {
    this.alertsSubject.next([]);
  }

  private typeOf(flightData:CompleteFlightData):FlightType {
    return flightData.type === 'Departure' ? 'Departure' : 'Arrival';
  }
}
