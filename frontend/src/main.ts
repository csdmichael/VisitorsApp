import { bootstrapApplication } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideIonicAngular } from '@ionic/angular/standalone';
import { AppComponent } from './app/app';
import { routes } from './app/routes';

bootstrapApplication(AppComponent, {
  providers: [provideIonicAngular({ mode: 'md' }), provideRouter(routes)]
}).catch(console.error);
