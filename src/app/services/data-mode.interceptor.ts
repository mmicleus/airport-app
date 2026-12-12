import { Injectable } from '@angular/core';
import { HttpEvent, HttpHandler, HttpInterceptor, HttpRequest } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment as env } from 'src/environments/environment';
import { DataModeService } from './data-mode.service';

// tells the backend which data to serve (live or demo) on every request to our own API.
// Other requests (Google Maps and the like) are left alone
@Injectable()
export class DataModeInterceptor implements HttpInterceptor {

  constructor(private dataMode:DataModeService) {}

  intercept(request:HttpRequest<unknown>, next:HttpHandler):Observable<HttpEvent<unknown>> {
    if (!request.url.startsWith(env.apiUrl)) {
      return next.handle(request);
    }
    return next.handle(request.clone({ setHeaders: { 'X-Data-Mode': this.dataMode.mode } }));
  }
}
