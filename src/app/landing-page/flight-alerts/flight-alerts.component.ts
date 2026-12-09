import { Component } from '@angular/core';
import { AlertKind } from './flight-alert-rules';
import { FlightAlert, FlightAlertService } from './flight-alert.service';

const ICONS:Record<AlertKind, string> = {
  departed: 'fa-plane-departure',
  approaching: 'fa-plane-arrival',
  landed: 'fa-circle-check',
  delayed: 'fa-clock',
  canceled: 'fa-ban',
  diverted: 'fa-route',
};

// stacked in-page alerts in the corner of the main page; they stay until dismissed, so none are missed
@Component({
  selector: 'app-flight-alerts',
  templateUrl: './flight-alerts.component.html',
  styleUrls: ['./flight-alerts.component.scss']
})
export class FlightAlertsComponent {

  alerts$ = this.alertService.alerts$;

  constructor(private alertService:FlightAlertService) {}

  icon(kind:AlertKind):string {
    return ICONS[kind];
  }

  dismiss(id:number):void {
    this.alertService.dismiss(id);
  }

  dismissAll():void {
    this.alertService.dismissAll();
  }

  trackById(_:number, alert:FlightAlert):number {
    return alert.id;
  }
}
