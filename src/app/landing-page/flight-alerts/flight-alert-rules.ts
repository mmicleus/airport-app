// Pure rules for main-page flight alerts: what changed between two schedule refreshes of a watched flight.
// No Angular imports, so the rules can be tested on their own.

export type FlightType = 'Arrival' | 'Departure';
export type AlertKind = 'departed' | 'approaching' | 'landed' | 'delayed' | 'canceled' | 'diverted';

// the parts of a schedule entry the rules read (structurally compatible with Flight in network.service.ts)
interface Moment { utc?:string | null, local?:string | null }
interface Side {
  airport?:{ name?:string | null } | null,
  scheduledTime?:Moment | null,
  revisedTime?:Moment | null,
  runwayTime?:Moment | null,
  actualTime?:Moment | null,
}
export interface AlertFlight {
  number:string,
  status:string,
  departure:Side,
  arrival:Side,
}

// what we last knew about a watched flight
export interface WatchState {
  number:string,
  type:FlightType,
  scheduledUtc:string,
  status:string,
  tookOff:boolean,
}

export interface AlertEvent { kind:AlertKind, title:string, detail:string }

const CANCELED = ['Canceled', 'CanceledUncertain'];
const AIRBORNE_OR_LANDED = ['EnRoute', 'Approaching', 'Arrived'];

function ownSide(type:FlightType, flight:AlertFlight):Side {
  return type === 'Arrival' ? flight.arrival : flight.departure;
}

function otherAirportName(type:FlightType, flight:AlertFlight):string {
  const side = type === 'Arrival' ? flight.departure : flight.arrival;
  return side?.airport?.name?.trim() || 'unknown airport';
}

// "HH:MM" from an AeroDataBox local time string such as "2026-12-09 14:05+00:00", or null
export function localClock(text?:string | null):string | null {
  const match = text?.match(/(?:T|\s)(\d{2}:\d{2})/);
  return match ? match[1] : null;
}

export function flightKey(type:FlightType, flight:AlertFlight):string {
  const number = flight.number.replace(/\s+/g, '').toUpperCase();
  return `${type}|${number}|${ownSide(type, flight).scheduledTime?.utc ?? ''}`;
}

// departures: left this airport; arrivals: left their origin (arrivals stay Expected/Delayed in the air, so the takeoff time counts too)
export function hasTakenOff(type:FlightType, flight:AlertFlight):boolean {
  if (flight.departure?.runwayTime?.utc) return true;
  return type === 'Departure' ? flight.status === 'Departed' : AIRBORNE_OR_LANDED.includes(flight.status);
}

// nothing left to alert about: landed here, departed from here, canceled or diverted
export function isFinished(type:FlightType, flight:AlertFlight):boolean {
  if (CANCELED.includes(flight.status) || flight.status === 'Diverted') return true;
  return type === 'Arrival' ? flight.status === 'Arrived' : hasTakenOff(type, flight);
}

// the current state is the baseline: watching a flight that's already Delayed doesn't alert at once
export function baseline(type:FlightType, flight:AlertFlight):WatchState {
  return {
    number: flight.number,
    type,
    scheduledUtc: ownSide(type, flight).scheduledTime?.utc ?? '',
    status: flight.status,
    tookOff: hasTakenOff(type, flight),
  };
}

export function diff(previous:WatchState, flight:AlertFlight):{ events:AlertEvent[], next:WatchState } {
  const type = previous.type;
  const events:AlertEvent[] = [];
  const next = baseline(type, flight);

  const other = otherAirportName(type, flight);
  const label = type === 'Arrival' ? `${flight.number} from ${other}` : `${flight.number} to ${other}`;
  const at = (moment?:Moment | null) => {
    const clock = localClock(moment?.local);
    return clock ? ` at ${clock}` : '';
  };
  const statusChanged = flight.status !== previous.status;

  if (statusChanged && CANCELED.includes(flight.status)) {
    events.push({ kind: 'canceled', title: 'Canceled', detail: `${label} has been canceled.` });
    return { events, next };
  }
  if (statusChanged && flight.status === 'Diverted') {
    events.push({ kind: 'diverted', title: 'Diverted', detail: `${label} has been diverted.` });
    return { events, next };
  }

  const landed = type === 'Arrival' && flight.status === 'Arrived' && previous.status !== 'Arrived';

  if (landed) {
    events.push({ kind: 'landed', title: 'Landed', detail: `${label} has landed${at(flight.arrival.runwayTime ?? flight.arrival.actualTime)}.` });
    return { events, next };
  }

  if (next.tookOff && !previous.tookOff) {
    const takeoff = flight.departure.runwayTime ?? flight.departure.actualTime;
    events.push(type === 'Arrival'
      ? { kind: 'departed', title: 'Took off', detail: `${label} took off${at(takeoff)}.` }
      : { kind: 'departed', title: 'Departed', detail: `${label} has departed${at(takeoff)}.` });
  }

  if (type === 'Arrival' && flight.status === 'Approaching' && statusChanged) {
    events.push({ kind: 'approaching', title: 'Landing soon', detail: `${label} is approaching and will land soon.` });
  }

  // delays come from the status alone: an alert each time it changes to Delayed. The new time is only shown, if known.
  if (flight.status === 'Delayed' && statusChanged) {
    const newTime = localClock(ownSide(type, flight).revisedTime?.local);
    const verb = type === 'Arrival' ? 'arrive' : 'depart';
    events.push({
      kind: 'delayed',
      title: 'Delayed',
      detail: newTime ? `${label} is delayed, now expected to ${verb} at ${newTime}.` : `${label} is delayed.`,
    });
  }

  return { events, next };
}
