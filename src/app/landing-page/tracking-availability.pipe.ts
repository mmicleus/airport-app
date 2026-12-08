import { Pipe, PipeTransform } from '@angular/core';
import { CompleteFlightData } from '../services/network.service';
import { LandingPageUtilityService, TrackingAvailability } from './landing-page-utility.service';

// Usage: flightData | trackingAvailability
// Pure, so it's recomputed only when the flight object changes (i.e. on a schedule refresh),
// not on every change detection.
@Pipe({
  name: 'trackingAvailability'
})
export class TrackingAvailabilityPipe implements PipeTransform {

  constructor(private tableUtility:LandingPageUtilityService){}

  transform(flightData:CompleteFlightData):TrackingAvailability {
    return this.tableUtility.getTrackingAvailability(flightData);
  }
}
