import { Component, Inject } from '@angular/core';
import { MAT_DIALOG_DATA } from '@angular/material/dialog';
import { CompleteFlightData } from 'src/app/services/network.service';
import { UtilityService } from 'src/app/services/utility.service';
import { LandingPageUtilityService } from '../landing-page-utility.service';

@Component({
  selector: 'app-flight-detail-modal',
  templateUrl: './flight-detail-modal.component.html',
  styleUrls: ['./flight-detail-modal.component.scss']
})
export class FlightDetailModalComponent {

    constructor(@Inject(MAT_DIALOG_DATA) public data: CompleteFlightData,private utility:UtilityService,private tableUtility:LandingPageUtilityService){
      
    }

    getAirportName(){
      if(this.data.type === "Arrival"){
        return this.data.flight.departure.airport.name;
      }
      else if(this.data.type === "Departure"){
        return this.data.flight.arrival.airport.name;
      }
      else return "---";
    }

    getPlannedTime(){

      if(this.data.type === "Arrival"){
        return this.utility.extractTime(this.data.flight.arrival.scheduledTime?.local ?? this.data.flight.arrival.scheduledTimeLocal);
      }
      else if(this.data.type === "Departure"){
        return this.utility.extractTime(this.data.flight.departure.scheduledTime?.local ?? this.data.flight.departure.scheduledTimeLocal);
      }
      else return "---";
    }

    getDateOfFlight(){
      if(this.data.type === "Arrival"){
        return this.utility.getFullFormattedDate(this.data.flight.arrival.scheduledTime?.local ?? this.data.flight.arrival.scheduledTimeLocal ?? '');
      }
      else if(this.data.type === "Departure"){
        return this.utility.getFullFormattedDate(this.data.flight.departure.scheduledTime?.local ?? this.data.flight.departure.scheduledTimeLocal ?? '');
      }
      else return "---";
    }

    // shared with the flight tables, so the modal and the tables always show the same status text
    getStatusStyles(){
      return this.tableUtility.getStylesByStatus(this.data);
    }

    getStatusMessage(){
      return this.tableUtility.getStatusMessage(this.data);
    }


    getSchTimeStyles(){
      let status = this.data.flight.status;
  
      switch(status){
        case "Delayed":
        case "Canceled":
          return {color:"#B6B9BF",textDecoration:"line-through"}
        break;
        default:
          return {color:"#41454D",textDecoration:"none"}
      }
    }

    // empty when the revised time is unknown, so the modal shows just "Delayed"
    getDelayDate(){
      const delayTime = this.tableUtility.getDelayTime(this.data);
      return delayTime ? this.utility.getFormattedDate(delayTime) : '';
    }

    getSourceAirportIATA(){
      let flightType = this.data.type;

      return flightType === "Arrival" ? this.data.flight.departure.airport.iata : this.data.airport.iata;
    }

    getSourceAirportName(){
      let flightType = this.data.type;

      return flightType === "Arrival" ? this.data.flight.departure.airport.name : this.data.airport.name;
    }

    getDestinationAirportIATA(){
      let flightType = this.data.type;

      return flightType === "Arrival" ? this.data.airport.iata : this.data.flight.arrival.airport.iata
    }

    getDestinationAirportName(){
      let flightType = this.data.type;

      return flightType === "Arrival" ? this.data.airport.name : this.data.flight.arrival.airport.name
    }

    getIATAcode2(){
      return this.data.airport.iata;
    }



}
