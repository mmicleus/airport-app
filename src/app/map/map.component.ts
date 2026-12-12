import { Component,ElementRef,Input, OnDestroy,OnInit, ViewChild } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import {Observable, Subscription, catchError, forkJoin, map, of} from 'rxjs'
import { CompleteAirportInfo, CompleteFlightData, Coords, FullFlightCoords, NetworkService } from 'src/app/services/network.service';
import { TrackingService } from './tracking.service';




type ResponseUnit = CompleteData | null;

interface MarkerProperties {
  position: {
    lat: number;
    lng: number;
  }
};



export interface CompleteData{
  // represents coords of the destination and source airports and the coords of the aircraft
  coords:FullFlightCoords,
  // Contains flight data
  completeFlightData:CompleteFlightData,
  markerColor:string,
  shown:boolean,
  // true while live tracking has failed and the aircraft is placed halfway along the route
  estimated?:boolean
}





@Component({
  selector: 'app-map',
  templateUrl: './map.component.html',
  styleUrls: ['./map.component.scss']
})
export class MapComponent implements OnDestroy,OnInit {
  // @Input() flightData:any;
  // @ViewChild('myMap') map!:ElementRef;


  myMap!:google.maps.Map
  markers:Array<google.maps.Marker> = [];



  flightData!:CompleteFlightData;
  coordsData!:FullFlightCoords;
  aircraftPosition!:google.maps.LatLngLiteral;
  srcAirportPosition!:google.maps.LatLngLiteral;
  srcAirportData!:any;
  destAirportData!:any;
  destAirportPosition!:google.maps.LatLngLiteral;
  trackedFlights:Array<CompleteData> = [];
  trackingErrors:string[] = [];
  trackingUnavailable = false;
  // selectedFlights:Array<CompleteData> = [];
  intervalInMinutes = 1;
  intervalID!:any;


    sub2!:Subscription;
    sub3!:Subscription;
    display:any;
    center:google.maps.LatLngLiteral = {lat:24, lng:12};
    zoom = 4;


  constructor(public activatedRoute:ActivatedRoute,
    public networkService:NetworkService,
    public trackingService:TrackingService){

  }


    ngOnInit(){

    if(!this.networkService.isLiveTrackingEnabled()){
      this.trackingUnavailable = true;
      return;
    }

        console.log(this.myMap)

    // let trackedFlights = 

    let trackedFlights = this.trackingService.getTrackedFlights()

    this.getTrackedFlights(trackedFlights);

    // refresh live positions on our own timer, by flight number, independent of the airport selected on the landing page
    this.intervalID = setInterval(this.updateTrackedFlights.bind(this), this.intervalInMinutes * 60000);

    }


    ngOnDestroy(): void {

      if(this.intervalID) clearInterval(this.intervalID)

      if(this.sub2){
        this.sub2.unsubscribe();
      }

      if(this.sub3){
        this.sub3.unsubscribe();
      }


          // this.sub1.unsubscribe();
          // this.sub2.unsubscribe();
      }

      handleMapInitialized(map: google.maps.Map){

        this.myMap = map;
        this.myMap.setOptions({streetViewControl:false})
        this.renderMarkers(this.trackedFlights);
  
        
        // this.markers.forEach((marker: MarkerProperties) => {
        //   new google.maps.Marker({
        //     position: marker.position,
        //     map,
        //   }).addListener('click',()=>{console.log("Event Captured")});
        // });
  
        console.log(this.myMap);
      }

    



    



    getTrackedFlights(flights:CompleteFlightData[]){
     if(flights.length === 0){
      this.handleComplexResponse([]);
      return;
     }

     this.sub2 =  forkJoin( flights.map( (flight:CompleteFlightData) => { return this.networkService.getFlightData(flight.flight.number).pipe(
        map((response) => {
          // live data: if it's lost again later, that gets a new alert
          this.clearTrackingErrors(flight.flight.number);
          return {
          coords:response,
          completeFlightData:flight,
          markerColor:"",
          shown:true
          }
        }),
        catchError((err) => {

          console.error(`Flight tracking request failed for ${flight.flight.number} (HTTP ${err?.status ?? 'unknown'}).`);
          // keep the flight tracked: a failed lookup is often temporary, and the next refresh retries it.
          // meanwhile show the aircraft halfway along its route
          return this.getEstimatedFlightData(flight, true);

        } )) }

        // catchError((err) => {console.log(err);return of('Oops!')})) }


        ) ).subscribe(this.handleComplexResponse.bind(this))
      // forkJoin( flights.map( (flight:CompleteFlightData) => this.networkService.getFlightData(flight.flight.number).pipe(catchError((err) => {console.log(err);return of('Oops!')})) ) ).subscribe(this.handleComplexResponse.bind(this))
    }


    isSelected(flight:CompleteFlightData){

      let nr = flight.flight.number;

      if(!this.trackedFlights.find(f => f.completeFlightData.flight.number === nr)) return false;
      return this.trackedFlights.find(f => f.completeFlightData.flight.number === nr)!.shown
    }


    updateTrackedFlights(){
        let flights = this.trackingService.getTrackedFlights();

    if(this.sub3) this.sub3.unsubscribe();

    if(flights.length === 0){
      this.handleUpdateResponse([]);
      return;
    }

    this.sub3 = forkJoin( flights.map( (flight:CompleteFlightData) => { return this.networkService.getFlightData(flight.flight.number).pipe(
        map((response) => {
          // live data replaces any estimated position
          this.clearTrackingErrors(flight.flight.number);
          return {
          coords:response,
          completeFlightData:flight,
          markerColor:"",
          shown:this.isSelected(flight)
          }
        }),
        catchError((err) => {
          
          console.error(`Flight tracking request failed for ${flight.flight.number} (HTTP ${err?.status ?? 'unknown'}).`);
          // keep the flight tracked and fall back to its last known position until a refresh succeeds;
          // with no position yet, show the aircraft halfway along its route
          const lastKnown = this.trackedFlights.find(f => f.completeFlightData.flight.number === flight.flight.number);
          if(!lastKnown) return this.getEstimatedFlightData(flight, true);

          if(!lastKnown.estimated) this.showTrackingError(flight.flight.number);
          return of(lastKnown)

        } )) } 

        // catchError((err) => {console.log(err);return of('Oops!')})) } 
        
        
        ) ).subscribe(this.handleUpdateResponse.bind(this))
      // forkJoin( flights.map( (flight:CompleteFlightData) => this.networkService.getFlightData(flight.flight.number).pipe(catchError((err) => {console.log(err);return of('Oops!')})) ) ).subscribe(this.handleComplexResponse.bind(this))
    }

    // builds a map entry for a flight with no live position: the aircraft sits at the midpoint of its route,
    // pointing towards the destination. Emits null when the route's airports can't be resolved.
    private getEstimatedFlightData(flight:CompleteFlightData, shown:boolean):Observable<CompleteData | null>{
      const isArrival = flight.type === "Arrival";
      const srcIcao = isArrival ? flight.flight.departure?.airport?.icao : flight.airport?.icao;
      const destIcao = isArrival ? flight.airport?.icao : flight.flight.arrival?.airport?.icao;

      if(!srcIcao || !destIcao){
        this.showTrackingError(flight.flight.number);
        // tracking failed: stop tracking the flight, so later visits and refreshes don't retry it and repeat the alert
        this.trackingService.removeTrackedFlight(flight.flight.number);
        return of(null);
      }

      return forkJoin([
        this.networkService.getRouteAirportData(srcIcao),
        this.networkService.getRouteAirportData(destIcao)
      ]).pipe(
        map(([source, destination]) => {
          if(!source.location || !destination.location ||
            !Number.isFinite(source.location.lat) || !Number.isFinite(source.location.lon) ||
            !Number.isFinite(destination.location.lat) || !Number.isFinite(destination.location.lon)){
            throw new Error(`Airport coordinates are missing for flight ${flight.flight.number}`);
          }

          const srcCoords = {lat:source.location.lat, lng:source.location.lon};
          const destCoords = {lat:destination.location.lat, lng:destination.location.lon};
          const midpoint = this.getGreatCircleMidpoint(srcCoords, destCoords);

          this.showTrackingError(flight.flight.number, true);

          const estimate:CompleteData = {
            coords:{
              srcAirport:{completeData:source, fullName:source.fullName, coords:srcCoords},
              destAirport:{completeData:destination, fullName:destination.fullName, coords:destCoords},
              geography:{
                altitude:0,
                direction:this.getBearing(midpoint, destCoords),
                aircraftCoords:midpoint
              },
              status:flight.flight.status ?? 'Unknown'
            },
            completeFlightData:flight,
            markerColor:"",
            shown,
            estimated:true
          };
          return estimate;
        }),
        catchError((err) => {
          console.error(`Could not place an estimated position for ${flight.flight.number}.`, err);
          this.showTrackingError(flight.flight.number);
          // tracking failed: stop tracking the flight, so later visits and refreshes don't retry it and repeat the alert
          this.trackingService.removeTrackedFlight(flight.flight.number);
          return of(null);
        })
      );
    }

    private toRadians(deg:number){ return deg * Math.PI / 180; }
    private toDegrees(rad:number){ return rad * 180 / Math.PI; }

    // midpoint along the shortest path over the globe, so it lies on the route line drawn between the airports
    private getGreatCircleMidpoint(a:Coords, b:Coords):Coords{
      const lat1 = this.toRadians(a.lat), lat2 = this.toRadians(b.lat);
      const lng1 = this.toRadians(a.lng);
      const dLng = this.toRadians(b.lng - a.lng);

      const bx = Math.cos(lat2) * Math.cos(dLng);
      const by = Math.cos(lat2) * Math.sin(dLng);

      const lat = Math.atan2(Math.sin(lat1) + Math.sin(lat2), Math.sqrt((Math.cos(lat1) + bx) ** 2 + by ** 2));
      const lng = lng1 + Math.atan2(by, Math.cos(lat1) + bx);

      return {lat:this.toDegrees(lat), lng:((this.toDegrees(lng) + 540) % 360) - 180};
    }

    // compass heading in degrees (0 = north) from one point towards another
    private getBearing(from:Coords, to:Coords):number{
      const lat1 = this.toRadians(from.lat), lat2 = this.toRadians(to.lat);
      const dLng = this.toRadians(to.lng - from.lng);

      const y = Math.sin(dLng) * Math.cos(lat2);
      const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLng);

      return (this.toDegrees(Math.atan2(y, x)) + 360) % 360;
    }

    private showTrackingError(flightNumber?:string, estimated = false){
      const message = !flightNumber
        ? 'Could not track flight. No live data available.'
        : estimated
          ? `No live data for flight ${flightNumber}. Showing an estimated position halfway along the route.`
          : `Could not track flight ${flightNumber}. No live data available.`;
      // refreshes run every interval, so don't stack the same message
      if(this.trackingErrors.includes(message)) return;
      // show each flight's alert once: not again on later visits to the map, or after it's dismissed
      if(flightNumber){
        if(this.trackingService.wasAlertShown(flightNumber, message)) return;
        this.trackingService.markAlertShown(flightNumber, message);
      }
      this.trackingErrors = [
        ...this.trackingErrors,
        message
      ];
    }

    // once live data arrives for a flight, its earlier "no live data" messages no longer apply
    private clearTrackingErrors(flightNumber:string){
      this.trackingErrors = this.trackingErrors.filter(message => !message.includes(`flight ${flightNumber}.`));
      this.trackingService.clearShownAlerts(flightNumber);
    }

    dismissTrackingError(index:number){
      this.trackingErrors = this.trackingErrors.filter((_, errorIndex) => errorIndex !== index);
    }


    // getSelectedFlights(flights:Array<CompleteData>){
      
      

 


    deleteAllMarkers(){

      if(!this.markers) return;
        this.markers.forEach((marker) => marker.setMap(null));
        this.markers.length = 0;
    }


     renderMarkers(flights:Array<CompleteData>){
        this.deleteAllMarkers();

     let shownFlights = this.trackedFlights.filter(flight => flight.shown === true)

     shownFlights.forEach((flight:CompleteData) => {

          let srcAirportMarker = new google.maps.Marker({
              position:flight.coords.srcAirport.coords,
              icon:this.getLocationIcon(flight.markerColor),
              map:this.myMap

          })

          let srcAirportWindow:google.maps.InfoWindow;
          let clickedSrcAirportWindow:boolean = false;

          srcAirportMarker.addListener('mouseover',()=>{
            if(clickedSrcAirportWindow) return;
           srcAirportWindow = this.openAirportInfoWindow(srcAirportMarker,flight.coords.srcAirport.completeData)
          })

          srcAirportMarker.addListener('click',()=>{
            if(clickedSrcAirportWindow) return;
            if(srcAirportWindow) srcAirportWindow.close();

            

            clickedSrcAirportWindow = true;
            
            srcAirportWindow = this.openAirportInfoWindow(srcAirportMarker,flight.coords.srcAirport.completeData)
            srcAirportWindow.addListener("closeclick",() => {clickedSrcAirportWindow = false;})
           })

          

          srcAirportMarker.addListener('mouseout',()=>{
            if(clickedSrcAirportWindow) return;

            if(srcAirportWindow) this.closeInfoWindow(srcAirportWindow)
          })

          // srcAirportMarker.addListener('click',()=>{
          //   this.openAirportInfoWindow(srcAirportMarker,flight.coords.srcAirport.completeData)
          // })

          let destAirportWindow:google.maps.InfoWindow;
          let destAirportWindowClicked:boolean = false;

          let destAirportMarker = new google.maps.Marker({
            position:flight.coords.destAirport.coords,
            icon:this.getLocationIcon(flight.markerColor),
            map:this.myMap

        })

        destAirportMarker.addListener('mouseover',()=>{
          if(destAirportWindowClicked) return;
          destAirportWindow = this.openAirportInfoWindow(destAirportMarker,flight.coords.destAirport.completeData)
        })

        destAirportMarker.addListener("click",() => {
            if(destAirportWindowClicked) return;
            if(destAirportWindow) destAirportWindow.close();

            destAirportWindowClicked = true;
            destAirportWindow = this.openAirportInfoWindow(destAirportMarker,flight.coords.destAirport.completeData)
            destAirportWindow.addListener("closeclick",()=>{destAirportWindowClicked = false;})
        })

        destAirportMarker.addListener('mouseout',()=>{
          if(destAirportWindowClicked) return;
            if(destAirportWindow) this.closeInfoWindow(destAirportWindow)
        })


        let aircraftWindow:google.maps.InfoWindow;
        let aircraftMarkerClicked:boolean = false;

        let aircraftMarker = new google.maps.Marker({
          position:flight.coords.geography.aircraftCoords,
          icon:this.getAircraftIcon(flight.markerColor,flight.coords.geography.direction),
          map:this.myMap
      })

      aircraftMarker.addListener('mouseover',()=>{
        if(aircraftMarkerClicked) return;
          aircraftWindow = this.openAircraftInfoWindow(aircraftMarker,flight)
      })

      aircraftMarker.addListener('click',()=>{
        if(aircraftMarkerClicked) return;
        if(aircraftWindow) aircraftWindow.close();

        aircraftMarkerClicked = true;
        aircraftWindow = this.openAircraftInfoWindow(aircraftMarker,flight)
        aircraftWindow.addListener("closeclick",()=>{aircraftMarkerClicked=false;})


      })

      aircraftMarker.addListener('mouseout',()=>{
        if(aircraftMarkerClicked) return;
        this.closeInfoWindow(aircraftWindow);
    
    })


      this.markers.push(srcAirportMarker,destAirportMarker,aircraftMarker);
     })
     }


     createAirportWindowElement(airport:CompleteAirportInfo){
          let elem = document.createElement('div');

          // elem.style.width = 'fit-content';
          // elem.style.maxWidth = '1000px';
          elem.style.padding = "1rem";


          elem.innerHTML = `<div class="container">
          <div class="row mb-2">
              <div class="col-6">
                  <div class="name-container">
                      <div  style="font-weight:bold; font-size:1.2rem;">Name</div>
                      <div style="font-weight:bold; font-size:0.9rem;">${airport.fullName}</div>
                  </div>
              </div>
              <div class="col-6">
                  <div class="icao-container">
                      <div  style="font-weight:bold; font-size:1.2rem;">ICAO</div>
                      <div style="font-weight:bold; font-size:0.9rem;">${airport.icao}</div>
                  </div>
              </div>
          </div>
          <div class="row">
              <div class="col-6">
                  <div class="country-container">
                      <div  style="font-weight:bold; font-size:1.2rem;">Country</div>
                      <div style="font-weight:bold; font-size:0.9rem;">${airport.country.name}</div>
                  </div>
              </div>
              <div class="col-6">
                  <div class="Iata-container">
                    <div  style="font-weight:bold; font-size:1.2rem;">IATA</div>
                    <div style="font-weight:bold; font-size:0.9rem;">${airport.iata ?? 'N/A'}</div>
                  </div>
              </div>
          </div>
      </div>

      <hr>

      <div class="container mt-4">
          <div class="row mb-2">
              <div class="col-6">
                  <div class="latitude-container">
                      <div  style="font-weight:bold; font-size:1.2rem;">Latitude</div>
                      <div style="font-weight:bold; font-size:0.9rem;">${airport.location.lat}</div>
                  </div>
              </div>
              <div class="col-6">
                <div class="elevation-container">
                  <div  style="font-weight:bold; font-size:1.2rem;">Elevation(ft)</div>
                  <div style="font-weight:bold; font-size:0.9rem;">${airport.elevation?.feet ?? 'N/A'}</div>
                </div>
              </div>
          </div>
          <div class="row">
              <div class="col-6">
                  <div class="longitude-container">
                      <div  style="font-weight:bold; font-size:1.2rem;">Longitude</div>
                      <div style="font-weight:bold; font-size:0.9rem;">${airport.location.lon}</div>
                  </div>
              </div>
              <div class="col-6">
              <div class="timezone-container">
                <div  style="font-weight:bold; font-size:1.2rem;">Time Zone</div>
                <div style="font-weight:bold; font-size:0.9rem;">${airport.timeZone}</div>
              </div>
              </div>
          </div>
      </div>`;

          return elem;
    
     }

     createAircraftWindowElement(flight:CompleteData){
      let elem = document.createElement('div')

      elem.style.padding = "1rem";


      let airlineLogoHTML = flight.completeFlightData.logo ? 
     // inline size: the window is built outside Angular, so component styles don't reach it
     ` <img src="${flight.completeFlightData.logo}" alt="${flight.completeFlightData.flight.airline.name} logo"
          style="display:block; width:8rem; max-width:100%; max-height:4rem; height:auto; object-fit:contain;">`
  : `<div style="font-weight:bold;font-size:1.5rem;">${flight.completeFlightData.flight.airline.name}</div>`;

       elem.innerHTML = `<div class="header mb-2" style="display: flex;">
       <div class="header-col-1">
           <div class="flight-nr" style="font-weight:bold; font-size:1.4rem;">${flight.completeFlightData.flight.number}</div>
       </div>
   </div>
   ${flight.estimated ? `<div class="mb-2" style="font-weight:bold; font-size:0.9rem;">Estimated position (no live data)</div>` : ''}
   <div class="info-flight-details mb-2" style="display: flex;">
       <div class="source-airport">
           <span class="iata-code" style="font-weight:bold; font-size:1.2rem;">${flight.coords.srcAirport.completeData.iata ?? flight.coords.srcAirport.completeData.icao}</span>
           <br>
           <span class="airport-subname" style="font-weight:bold; font-size:0.9rem;">${flight.coords.srcAirport.completeData.shortName ?? ''}</span>
       </div>
       

       <div class="d-flex align-items-center plane-logo ms-3 me-3" ><i class="fa-solid fa-plane"></i></div>
       
       <div class="destination-airport">
           <span class="iata-code" style="font-weight:bold; font-size:1.2rem;">${flight.coords.destAirport.completeData.iata ?? flight.coords.destAirport.completeData.icao}</span>
           <br>
           <span class="airport-subname" style="font-weight:bold; font-size:0.9rem;">${flight.coords.destAirport.completeData.shortName ?? ''}</span>
       </div>
   </div>

   <div class="aircraft-info mb-2" style="display: flex;">
       <div class="aircraft-type"  style="margin-right:1rem">
           <span style="font-weight:bold; font-size:1.2rem;">Aircraft Type</span><br>
           <span style="font-weight:bold; font-size:0.9rem;">${flight.completeFlightData.flight.aircraft?.model ?? 'Unknown'}</span>
       </div>
   </div>

   <div class="flight-details">
       <div class="location d-flex">

       <div class="mb-2 me-3">
          <div class="lat" style="font-weight:bold; font-size:1.2rem;">Latitude</div>
          <span style="font-weight:bold; font-size:0.9rem;">${flight.coords.geography.aircraftCoords.lat}</span>
       </div>
           
       <div class="mb-2">
          <div class="lng" style="font-weight:bold; font-size:1.2rem;">Longitude</div>
          <span style="font-weight:bold; font-size:0.9rem;">${flight.coords.geography.aircraftCoords.lng}</span>
       </div>
           

       </div>

       <div class="altitude">
           <div style="font-weight:bold; font-size:1.2rem;">Altitude</div>

         <span style="font-weight:bold; font-size:0.9rem;">
           <span>${flight.estimated ? 'Unknown' : `${flight.coords.geography.altitude} m`}</span>
       </span>   
           
       </div>

   </div>

   <div class="airline-logo d-flex justify-content-center mt-3" >
          ${airlineLogoHTML}
    </div>`

           return elem;
     }



     openAircraftInfoWindow(marker:google.maps.Marker,flight:CompleteData){

      console.log("flight information:")
      console.log(flight)
        let infoWindow = new google.maps.InfoWindow({
          content: this.createAircraftWindowElement(flight)
        });

        infoWindow.open({
          map:this.myMap,
          anchor:marker
        })

        return infoWindow;
     }

     openAirportInfoWindow(marker:google.maps.Marker,airport:CompleteAirportInfo){

      let infoWindow = new google.maps.InfoWindow({
        content:this.createAirportWindowElement(airport),
        maxWidth:1000
      });

      infoWindow.setContent(infoWindow.getContent())

      infoWindow.open({
        map:this.myMap,
        anchor:marker
      })

      return infoWindow;

   }

   closeInfoWindow(window:google.maps.InfoWindow){
      window.close();
   }





    handleComplexResponse(resp:Array<ResponseUnit>){
      console.log(resp)

      this.trackedFlights = resp.filter((response): response is CompleteData => response !== null)
      this.trackedFlights.forEach((flight,index) => flight.markerColor = this.getColorByIndex(index))

      this.renderMarkers(this.trackedFlights);
      // this.selectedFlights = [...this.trackedFlights];

      // this.selectedFlights = this.getSelectedFlights(this.trackedFlights);



      // this.trackingService.onTrackedFlightsUpdated(this.trackedFlights);
      this.trackingService.onTrackedFlightsUpdated([...this.trackedFlights]);

      console.log(this.trackedFlights);
    }


    getShownFlights(){
      return this.trackedFlights.filter(flight => flight.shown === true)
    }

    findAvailableColor(assignedColors:string[]){
      let colors = ["kaki","yellow","black","blue","green","grey","orange","pink","purple","red"]

     let markerColor = colors.find((color:string) => !this.trackedFlights.map((f) => f.markerColor).includes(color) && !assignedColors.includes(color) )

      if(markerColor) return markerColor

      return "";


    }


    getMarkerColor(flight:CompleteData,assignedColors:string[]){
      let elem = this.trackedFlights.find((elem) => elem.completeFlightData.flight.number === flight.completeFlightData.flight.number)

      if(!elem) return this.findAvailableColor(assignedColors)
      
      return elem.markerColor;

    }


    handleUpdateResponse(resp:Array<ResponseUnit>){
      
      let aux = resp.filter((response): response is CompleteData => response !== null)

      let assignedColors:string[] = [];


     aux.forEach((flight) => flight.markerColor = this.getMarkerColor(flight,assignedColors))



      this.trackedFlights = aux;
      this.trackedFlights.forEach((flight,index) => flight.markerColor = this.getColorByIndex(index))


      this.renderMarkers(this.trackedFlights);


     console.log("selected flights");

     console.log(this.getShownFlights())
      // this.selectedFlights = [...this.trackedFlights];

      // this.selectedFlights = this.getSelectedFlights(this.trackedFlights);


      this.trackingService.onTrackedFlightsUpdated([...this.trackedFlights]);

      console.log(this.trackedFlights);
    }


    handleResponse(data:FullFlightCoords){
      console.log(data);

      this.coordsData = data;

      // this.aircraftPosition = {lat:this.coordsData.geography.latitude,lng:this.coordsData.geography.longitude}


      // this.srcAirportPosition = this.coordsData.srcAirportCoords;
      // this.destAirportPosition = this.coordsData.destAirportCoords;
    }

    handleError(error:any){
      console.error(`Flight tracking request failed (HTTP ${error?.status ?? 'unknown'}).`);
      this.showTrackingError();
    }




    // getAirportCoords(icao:string,aiportType:string){
    //     this.networkService.getAirportData(icao).subscribe((data) => {
    //         if(aiportType === "src"){
    //           this.srcAirportData = data;
    //           this.srcAirportPosition = {lat:data.location.lat,lng:data.location.lon}
    //         }else{
    //           this.destAirportData = data;
    //           this.destAirportPosition = {lat:data.location.lat,lng:data.location.lon}
    //         }

    //         console.log(data);
    //     })
    // }

    moveMap(event:google.maps.MapMouseEvent){
      if(event.latLng!=null)
      this.center = (event.latLng.toJSON())
    }

    onAirportClicked(config:{coords:Coords,zoom:number}){
        this.centerAndZoomMap(config.coords,config.zoom)
    }

    centerAndZoomMap(coords:Coords,zoom:number){
        this.center = coords;
        // this.zoom = zoom;
        this.myMap.setZoom(zoom)

    }

    showSrcAirportWindow(event:Event,airportInfo:CompleteAirportInfo){

      console.log("Source Airport:")
      console.log(airportInfo)
        // flight.completeFlightData.
    }

    showDestAirportWindow(event:Event,airportInfo:CompleteAirportInfo){
      console.log("Destination Airport:")
      console.log(airportInfo)
    }

    showAircraftCoordsWindow(event:Event,flight:CompleteData){
      console.log("Complete Data:");
      console.log(flight);
    }

    onMapClicked(){
      console.log("map clicked");
    }

    // markers: MarkerProperties[] = [
    //   { position: { lat: 48.8584, lng: 2.2945 }}, // Eiffel Tower
    //   { position: { lat: 48.8606, lng: 2.3376 }}, // Louvre Museum
    //   { position: { lat: 48.8530, lng: 2.3499 }}, // Cathédrale Notre-Dame de Paris
    // ];

    




    move(event:google.maps.MapMouseEvent){
      if(event.latLng != null)
        this.display = event.latLng.toJSON();
    }

    deleteTrackedFlight(index:number){
      let newArray = [];
  
      for(let i = 0;i < this.trackedFlights.length;i++){
        if(i!==index) newArray.push(this.trackedFlights[i])
  
      }
  
      this.trackedFlights = newArray;

      this.renderMarkers(this.trackedFlights)
    }

    deleteFlight(flightNumber:string){
      let flightToDelete = this.trackedFlights.find((f) => f.completeFlightData.flight.number === flightNumber)

      if(!flightToDelete) return;
      let index = this.trackedFlights.indexOf(flightToDelete)

      // this.trackedFlights.splice(index,1);
      this.deleteTrackedFlight(index)

      this.trackingService.removeTrackedFlight(flightNumber);
    }

    // marker functionality
    markerOptions:google.maps.MarkerOptions = {draggable: false}
    markerPositions:google.maps.LatLngLiteral[] = [];

    addMarker(event:google.maps.MapMouseEvent){
      if(event.latLng != null)
        this.markerPositions.push(event.latLng.toJSON())
    }

    centerMap(coords:Coords){
      
      this.center = coords;
      this.myMap.setZoom(12);
      // this.zoom = 12;
    }

    addSelectedFlight(flight:CompleteData){
      let aux = this.trackedFlights.find((f) => f.completeFlightData.flight.number === flight.completeFlightData.flight.number)
      // this.selectedFlights.push(flight);

      if(!aux) return;
      aux.shown = true;


      this.renderMarkers(this.trackedFlights)

      console.log("added flight:");
      console.log(aux)
    }


    removeSelectedFlight(flightNr:string){
      // let aux = this.selectedFlights.find((flight) => flight.completeFlightData.flight.number === flightNr)
      let aux = this.trackedFlights.find((flight) => flight.completeFlightData.flight.number === flightNr)

      if(!aux) return;

      aux.shown = false;

      this.renderMarkers(this.trackedFlights)

      console.log("remove flight:");
      console.log(aux);

      // this.selectedFlights.splice(this.selectedFlights.indexOf(aux),1)
    }



    getColorByIndex(index:number){
      let colors = ["kaki","yellow","black","blue","green","grey","orange","pink","purple","red"]

      return colors[index]
    }

    


    // getLocationIcon(color:string){

    //   // let color = this.getColorByIndex(index)
      
    //   return {
    //             icon: `assets/markers/location-${color}.svg`
    //          } 
    // }

    // the pin SVGs are 1em tall (16px by default) with a 384x512 viewBox, i.e. 12x16px; drawn here at 1.2x that
    private readonly airportMarkerScale = 1.5;

    getLocationIcon(color:string):google.maps.Icon{

      // let color = this.getColorByIndex(index)

      const width = 12 * this.airportMarkerScale;
      const height = 16 * this.airportMarkerScale;

      return {
        url:`assets/markers/location-${color}.svg`,
        scaledSize:new google.maps.Size(width, height),
        // keep the pin's tip on the airport
        anchor:new google.maps.Point(width / 2, height)
      }

    }

    getCircleIcon(color:string){

      
      return `assets/markers/circle-${color}.svg`;
      
    }

    getAircraftIcon(color:string,direction:number):google.maps.Symbol{
      const colors:Record<string,string> = {
        kaki:"#9ea016",
        yellow:"#ffee00",
        black:"#000000",
        blue:"#001eff",
        green:"#11ff00",
        grey:"#79747b",
        orange:"#ff9500",
        pink:"#ff00f7",
        purple:"#9900ff",
        red:"#ff0000"
      };

      return {
        path:"M 0 -14 L 2.3 -4.3 L 11 1.4 L 11 3.8 L 2.3 1.7 L 2.3 9.1 L 5.5 11 L 5.5 13 L 0 11.7 L -5.5 13 L -5.5 11 L -2.3 9.1 L -2.3 1.7 L -11 3.8 L -11 1.4 L -2.3 -4.3 Z",
        fillColor:colors[color] ?? "#0b1b34",
        fillOpacity:1,
        strokeColor:"#ffffff",
        strokeWeight:1,
        rotation:Number.isFinite(direction) ? direction : 0,
        scale:1.15
      };
    }

    // getCircleIcon(color:string){

      
    //   return {
    //     icon: `assets/markers/circle-${color}.svg`
    //   } 
    // }


    getMapHeight(){
      return "calc(100vh-3.5rem)"
    }


}
