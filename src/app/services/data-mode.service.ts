import { Injectable } from '@angular/core';

export type DataMode = 'live' | 'demo';

const STORAGE_KEY = 'dataMode';

// the visitor's choice between live data and the recorded demo data. Saved in the browser, so it lasts across visits;
// live is the default. The backend reads it from the X-Data-Mode header (see DataModeInterceptor)
@Injectable({
  providedIn: 'root'
})
export class DataModeService {

  get mode():DataMode {
    try {
      return localStorage.getItem(STORAGE_KEY) === 'demo' ? 'demo' : 'live';
    } catch {
      // storage blocked (e.g. some private browsing modes): stay on the default
      return 'live';
    }
  }

  // saves the choice and restarts the app, so the schedule, tracked flights and caches all start fresh in the new mode
  setMode(mode:DataMode){
    try {
      localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // can't be saved: the reload would come back in the old mode, so don't reload
      console.error('Could not save the data mode: browser storage is unavailable.');
      return;
    }
    window.location.reload();
  }
}
