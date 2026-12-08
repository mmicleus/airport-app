import { Component, ElementRef, HostListener, OnDestroy, OnInit } from '@angular/core';
import { FormGroup,Validators,FormControl } from '@angular/forms';
import {Output} from '@angular/core'
import {EventEmitter} from '@angular/core'
import { Observable, Subject, Subscription, catchError, debounce, defer, distinctUntilChanged, finalize, map, merge, of, switchMap, timer } from 'rxjs';
import { AirportData, NetworkService } from 'src/app/services/network.service';

const MIN_SEARCH_LENGTH = 3;
const SEARCH_DEBOUNCE_MS = 300;
const RECENT_AIRPORTS_KEY = 'recentAirports';
const MAX_RECENT_AIRPORTS = 5;

// what the dropdown shows: search results, or the recently picked airports
interface SuggestionsView {
  items:Array<AirportData> | null,
  isRecent:boolean
}

@Component({
  selector: 'app-filters',
  templateUrl: './filters.component.html',
  styleUrls: ['./filters.component.scss']
})
export class FiltersComponent implements OnInit, OnDestroy {
    @Output() airportSelected:EventEmitter<AirportData> = new EventEmitter<AirportData>();
    form!:FormGroup;

    // null = dropdown hidden, [] = "no results" message, otherwise the list of suggestions
    airportSuggestions:Array<AirportData> | null = null;
    isLoading = false;
    // the term the current suggestions belong to, shown in the "no results" message
    searchedTerm = '';
    // index of the suggestion highlighted with the arrow keys or the mouse, -1 when none is
    activeIndex = -1;
    // true when the dropdown lists recently picked airports instead of search results
    showingRecent = false;

    // emits when the user presses Enter / the search button, to search immediately without waiting for the debounce
    private submittedTerm$ = new Subject<string>();
    // emits to close the dropdown and cancel any request still in flight
    private close$ = new Subject<null>();
    private searchSubscription?:Subscription;

    constructor(public network:NetworkService, private elementRef:ElementRef<HTMLElement>){}

  ngOnInit(){
    this.form = new FormGroup({
      searchAirport:new FormControl(null,[Validators.required])
    })

    const typedTerm$:Observable<string> = this.form.get('searchAirport')!.valueChanges.pipe(
      map((value:string | null) => (value ?? '').trim()),
      // wait until the user stops typing before searching, but clear an emptied input straight away
      debounce(term => timer(term ? SEARCH_DEBOUNCE_MS : 0)),
      // skip the search if the text hasn't actually changed (e.g. "Lon" -> "Lond" -> "Lon" within the debounce window)
      distinctUntilChanged()
    );

    // Enter always searches, even for the same term, so the dropdown can be reopened after a selection
    this.searchSubscription = merge(typedTerm$, this.submittedTerm$, this.close$).pipe(
      // switchMap cancels a pending request when a newer term arrives, so stale results never overwrite fresh ones
      switchMap(term => this.fetchSuggestions(term))
    ).subscribe(view => {
      this.airportSuggestions = view.items;
      this.showingRecent = view.isRecent;
      this.activeIndex = -1;
    });
  }

  // true when the list of suggestions is visible (not loading and at least one result)
  get isListOpen():boolean{
    return !this.isLoading && !!this.airportSuggestions?.length;
  }

  optionId(index:number):string{
    return `airport-option-${index}`;
  }

  onSearchKeydown(event:KeyboardEvent){
    switch (event.key) {
      case 'ArrowDown':
      case 'ArrowUp': {
        // prevent the cursor from jumping to the start / end of the input
        event.preventDefault();

        if (!this.isListOpen) {
          // reopen the dropdown, e.g. after it was closed with Escape
          this.search();
          return;
        }

        const count = this.airportSuggestions!.length;
        const step = event.key === 'ArrowDown' ? 1 : -1;
        // wrap around: down from the last goes to the first, up from none / the first goes to the last
        this.activeIndex = this.activeIndex === -1 && step === -1
          ? count - 1
          : (this.activeIndex + step + count) % count;
        break;
      }

      case 'Enter':
        // with a highlighted suggestion, Enter selects it instead of submitting the form (which would search again)
        if (this.isListOpen && this.activeIndex >= 0) {
          event.preventDefault();
          this.loadAirport(this.airportSuggestions![this.activeIndex]);
        }
        break;

      case 'Escape':
        this.closeSuggestions();
        break;
    }
  }

  ngOnDestroy(){
    this.searchSubscription?.unsubscribe();
  }

  // close the dropdown when the user clicks anywhere outside the search component
  @HostListener('document:click', ['$event.target'])
  onDocumentClick(target:EventTarget | null){
    if (this.airportSuggestions === null && !this.isLoading) {
      return;
    }

    if (!(target instanceof Node) || !this.elementRef.nativeElement.contains(target)) {
      this.closeSuggestions();
    }
  }

  search(){
    const term = (this.form.get('searchAirport')?.value ?? '').trim();
    this.submittedTerm$.next(term);
  }

  // show the recent airports when the user focuses an empty search box
  onSearchFocus(){
    const term = (this.form.get('searchAirport')?.value ?? '').trim();

    if (!term && !this.isListOpen) {
      this.submittedTerm$.next(term);
    }
  }

  closeSuggestions(){
    this.close$.next(null);
  }

  loadAirport(airportDetails:AirportData){
    this.closeSuggestions();
    this.saveRecentAirport(airportDetails);
    this.airportSelected.emit(airportDetails);
  }

  // a null term closes the dropdown, an empty term shows the recent airports
  private fetchSuggestions(term:string | null):Observable<SuggestionsView>{
    if (term === '') {
      const recent = this.getRecentAirports();
      return of({ items: recent.length ? recent : null, isRecent: true });
    }

    if (term === null || term.length < MIN_SEARCH_LENGTH) {
      return of({ items: null, isRecent: false });
    }

    // defer runs when switchMap subscribes, i.e. after the previous request was cancelled (and its finalize ran)
    return defer(() => {
      this.isLoading = true;
      this.searchedTerm = term;

      return this.network.getAirportSuggestions(term);
    }).pipe(
      map(response => ({ items: response.items ?? [], isRecent: false })),
      // handle errors here so a failed request doesn't end the search stream
      catchError(error => {
        console.log(error);
        return of({ items: null, isRecent: false });
      }),
      finalize(() => this.isLoading = false)
    );
  }

  // most recently picked first; returns [] if nothing is stored or the stored value is invalid
  private getRecentAirports():Array<AirportData>{
    try {
      const stored = JSON.parse(localStorage.getItem(RECENT_AIRPORTS_KEY) ?? '[]');

      if (!Array.isArray(stored)) {
        return [];
      }

      return stored
        .filter(airport => typeof airport?.icao === 'string' && typeof airport?.name === 'string')
        .slice(0, MAX_RECENT_AIRPORTS);
    } catch {
      // invalid JSON, or localStorage blocked (e.g. some private browsing modes)
      return [];
    }
  }

  private saveRecentAirport(airport:AirportData){
    // move the airport to the top, without keeping a duplicate further down
    const recent = [
      airport,
      ...this.getRecentAirports().filter(existing => existing.icao !== airport.icao)
    ].slice(0, MAX_RECENT_AIRPORTS);

    try {
      localStorage.setItem(RECENT_AIRPORTS_KEY, JSON.stringify(recent));
    } catch {
      // storage full or blocked: recent searches are a nice-to-have, so ignore it
    }
  }
}
