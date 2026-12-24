import { Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterOutlet } from '@angular/router';
import { IonApp, IonContent } from '@ionic/angular/standalone';
import { Api } from './api';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, IonApp, IonContent],
  template: `
    <ion-app><ion-content>
      <div class="app-shell" [class.kiosk-shell]="kiosk()">
        <header class="topbar">
          <a class="brand" [routerLink]="kiosk() ? null : (api.user() ? '/dashboard' : '/login')" aria-label="Community Check-In home">
            <span class="microsoft-logo" aria-label="Microsoft"><i></i><i></i><i></i><i></i></span>
            <span class="brand-divider"></span><span>Community <strong>Check-In</strong></span>
          </a>
          @if (!kiosk() && api.user(); as user) {
            <nav aria-label="Staff navigation">
              <a routerLink="/dashboard">Workspace</a><a routerLink="/reports">Reports</a>
              <span class="avatar">{{ user.name.slice(0, 1) }}</span>
              <span class="user-label">{{ user.name }}<small>{{ user.role }}</small></span>
              <button class="text-button" (click)="logout()" [disabled]="loggingOut">Sign out</button>
            </nav>
          }
        </header>
        @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
        <main><router-outlet /></main>
        <footer><span>Michael Yaacoub <span class="footer-separator">|</span> Sr Solution Engineer</span>
          <span><a href="https://www.linkedin.com/in/michael-yaacoub-7a46436/" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a>
          <span class="footer-separator">|</span><a href="https://github.com/csdmichael/VisitorsApp" target="_blank" rel="noopener noreferrer">GitHub ↗</a></span>
        </footer>
      </div>
    </ion-content></ion-app>`
})
export class AppComponent {
  readonly api = inject(Api);
  readonly router = inject(Router);
  readonly kiosk = signal(location.pathname.startsWith('/kiosk/'));
  error = ''; loggingOut = false;
  constructor() {
    this.router.events.subscribe(event => {
      if (event instanceof NavigationEnd) {
        this.kiosk.set(event.urlAfterRedirects.startsWith('/kiosk/'));
        this.error = '';
        if (this.kiosk()) this.api.user.set(null);
      }
    });
  }
  async logout(): Promise<void> {
    this.loggingOut = true; this.error = '';
    try { await this.api.request('/auth/logout', 'POST'); this.api.user.set(null); await this.router.navigateByUrl('/login'); }
    catch (error) { this.error = error instanceof Error ? error.message : String(error); }
    finally { this.loggingOut = false; }
  }
}
