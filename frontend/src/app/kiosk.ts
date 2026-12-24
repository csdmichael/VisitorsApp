import { Component, inject, OnDestroy, OnInit } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/standalone';
import { Api, ApiError, PageState } from './api';
import { KioskSession, KioskVisitor, CheckIn } from './models';

@Component({
  standalone: true, imports: [FormsModule, RouterLink, IonButton, DatePipe],
  template: `
    <div class="kiosk-page">
      <div class="kiosk-top"><span class="eyebrow">THE SALVATION ARMY · VISITOR CHECK-IN</span><a routerLink="/login" class="text-button">Staff sign in ↗</a></div>
      @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
      @if (session) {
        <div class="kiosk-heading"><span class="badge" [class.inactive]="!session.active">{{ session.active ? '● Check-in is open' : 'Session closed' }}</span><h1>Welcome to<br><span>{{ session.site_name }}</span></h1><p class="muted">{{ session.day | date:'fullDate' }}</p></div>
        <section class="card kiosk-card">
          @if (!session.active) { <div class="kiosk-result"><span class="icon-tile">◷</span><h2>Check-in is closed</h2><p class="muted">Please ask a staff member to activate a session.</p><button class="button secondary" (click)="refresh()" [disabled]="busy">Check again</button></div> }
          @else if (success) { <div class="kiosk-result" role="status" aria-live="polite"><span class="success-circle">✓</span><h2>You're checked in!</h2><p>{{ success }}</p><span class="muted">We're glad you're here.</span></div> }
          @else {
            <span class="icon-tile blue">♙</span><h2>Let's get you checked in.</h2><p class="muted">Start typing your name, then select it below.</p>
            <label class="kiosk-search">Your name<input #nameInput type="search" name="name" placeholder="Search your name…" autocomplete="off" [(ngModel)]="query" (ngModelChange)="search()" [disabled]="busy" aria-describedby="kiosk-help"></label>
            <p class="small muted" id="kiosk-help">Type at least two characters, then select your name. Need help? Ask a staff member.</p>
            <div class="autocomplete-results" aria-live="polite">
              @if (searching) { <p class="muted">Finding your name…</p> }
              @for (visitor of visitors; track visitor.id) { <button class="visitor-option" (click)="checkin(visitor)" [disabled]="busy || visitor.checked_in"><span class="avatar soft">{{ visitor.name.slice(0, 1) }}</span><span>{{ visitor.name }}</span><span class="option-action">{{ visitor.checked_in ? '✓ Checked in' : 'Check in →' }}</span></button> }
              @if (!searching && searched && !visitors.length) { <div class="empty-state"><h3>No matching names</h3><p>Please try a different spelling or ask a staff member to register you.</p></div> }
            </div>
            @if (busy) { <p role="status">Checking you in…</p> }
          }
        </section>
        <div class="kiosk-counter"><span class="counter-icon">✓</span><div><strong>{{ session.visited }} <span>/ {{ session.registered }}</span></strong><p>visitors checked in today</p></div><progress [value]="session.visited" [max]="session.registered || 1" aria-label="Today's check-in progress"></progress></div>
      } @else { <section class="card kiosk-card empty-state"><h2>{{ busy ? 'Opening check-in…' : 'Kiosk unavailable' }}</h2><p class="muted">A staff member can help you find an active kiosk.</p>@if (!busy) { <ion-button (click)="refresh()">Try again</ion-button> }</section> }
      <p class="kiosk-note">A little less waiting. A little more community. ♡</p>
    </div>`
})
export class KioskComponent extends PageState implements OnInit, OnDestroy {
  api = inject(Api); route = inject(ActivatedRoute);
  token = encodeURIComponent(this.route.snapshot.paramMap.get('token') || '');
  session: KioskSession | null = null; query = ''; visitors: KioskVisitor[] = [];
  searching = false; searched = false; success = '';
  private version = 0; private destroyed = false;
  private staffSignedOut = false;
  private interval: ReturnType<typeof setInterval> | undefined;
  private resetTimer: ReturnType<typeof setTimeout> | undefined;
  ngOnInit(): void {
    this.api.user.set(null);
    this.refresh();
    this.interval = setInterval(() => { if (this.staffSignedOut && !this.busy && !this.success) void this.poll(); }, 15000);
  }
  ngOnDestroy(): void { this.destroyed = true; ++this.version; clearInterval(this.interval); clearTimeout(this.resetTimer); }
  refresh(): void {
    void this.run(async () => {
      if (!this.staffSignedOut) {
        try { await this.api.request('/auth/logout', 'POST'); }
        catch (error) { if (!(error instanceof ApiError && error.status === 401)) throw error; }
        this.staffSignedOut = true;
      }
      await this.poll();
    });
  }
  private async poll(): Promise<void> {
    try { const session = await this.api.request<KioskSession>(`/kiosk/${this.token}`); if (!this.destroyed) { this.session = session; if (!session.active) { ++this.version; this.visitors = []; this.query = ''; this.searching = false; } } }
    catch (error) { if (!this.destroyed) this.handleError(error); }
  }
  private handleError(error: unknown): void {
    this.error = error instanceof Error ? error.message : String(error);
    if (error instanceof ApiError && error.status === 410) {
      ++this.version; this.visitors = []; this.query = ''; this.searched = false; this.searching = false; this.success = '';
      if (this.session) this.session = { ...this.session, active: false };
    }
  }
  search(): void {
    const version = ++this.version; this.error = ''; this.searched = false; this.visitors = [];
    if (this.query.trim().length < 2) { this.searching = false; return; }
    this.searching = true;
    setTimeout(() => {
      if (version !== this.version || this.destroyed) return;
      void this.api.request<KioskVisitor[]>(`/kiosk/${this.token}/visitors?q=${encodeURIComponent(this.query.trim())}`)
        .then(visitors => { if (version === this.version && !this.destroyed) { this.visitors = visitors; this.searched = true; } })
        .catch((error: unknown) => { if (version === this.version && !this.destroyed) this.handleError(error); })
        .finally(() => { if (version === this.version && !this.destroyed) this.searching = false; });
    }, 250);
  }
  checkin(visitor: KioskVisitor): void {
    if (visitor.checked_in || !this.session?.active) return;
    void this.run(async () => {
      ++this.version; this.searching = false;
      let result: CheckIn;
      try { result = await this.api.request<CheckIn>(`/kiosk/${this.token}/checkin`, 'POST', { visitor_id: visitor.id }); }
      catch (error) { if (!this.destroyed) this.handleError(error); throw error; }
      if (this.destroyed) return;
      this.session = { ...this.session!, visited: result.visited, registered: result.registered };
      this.success = result.message; this.visitors = []; this.query = ''; this.searched = false;
      this.resetTimer = setTimeout(() => {
        if (this.destroyed) return;
        this.success = '';
        setTimeout(() => document.querySelector<HTMLInputElement>('.kiosk-search input')?.focus(), 0);
      }, 1000);
    });
  }
}
