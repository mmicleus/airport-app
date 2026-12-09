import { Component } from '@angular/core';
import { map } from 'rxjs';
import { NetworkService } from '../services/network.service';

@Component({
  selector: 'app-navbar',
  templateUrl: './navbar.component.html',
  styleUrls: ['./navbar.component.scss']
})
export class NavbarComponent {

  // true when the backend serves recorded sample data (DEMO_MODE)
  demo$ = this.networkService.getStatus().pipe(map(status => status.demo === true));

  constructor(private networkService:NetworkService){}

}
