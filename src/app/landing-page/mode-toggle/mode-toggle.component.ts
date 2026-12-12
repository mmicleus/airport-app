import { Component } from '@angular/core';
import { NetworkService } from 'src/app/services/network.service';
import { DataMode, DataModeService } from 'src/app/services/data-mode.service';

// LIVE | DEMO switch on the main page. The highlighted side is the mode the backend actually served
// (from /status), so it stays right even when the server can only offer one mode
@Component({
  selector: 'app-mode-toggle',
  templateUrl: './mode-toggle.component.html',
  styleUrls: ['./mode-toggle.component.scss']
})
export class ModeToggleComponent {

  status$ = this.networkService.getStatus();

  constructor(private networkService:NetworkService, private dataMode:DataModeService) {}

  select(mode:DataMode, currentlyDemo:boolean){
    const current:DataMode = currentlyDemo ? 'demo' : 'live';
    if (mode === current) return;
    this.dataMode.setMode(mode);
  }
}
