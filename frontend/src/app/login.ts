import { Component, inject, OnDestroy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { IonButton } from '@ionic/angular/standalone';
import { Api, PageState } from './api';
import { User } from './models';

@Component({
  standalone: true, imports: [FormsModule, IonButton],
  template: `
    <div class="login-layout">
      <section class="login-story">
        <span class="eyebrow">THE SALVATION ARMY · COMMUNITY SERVICES</span>
        <h1>A warm welcome.<br><span>A simple check-in.</span></h1>
        <p>Less time at the desk. More time making a difference. Bring your community together with a seamless visitor experience.</p>
        <div class="welcome-art" aria-hidden="true"><div class="art-orbit"></div><span class="art-person p1">●</span><span class="art-person p2">●</span><span class="art-person p3">●</span><div class="art-card">✓ <span>You're welcome here<small>Every visit matters.</small></span></div></div>
        <div class="story-features"><span>✓ Simple & secure</span><span>✓ Built for your community</span></div>
      </section>
      <section class="login-card card">
        <span class="icon-tile">↗</span><h2>Welcome back</h2><p class="muted">Sign in to manage your sites and welcome visitors.</p>
        @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
        @if (notice) { <div class="alert success" role="status">{{ notice }}</div> }
        <form (ngSubmit)="submit()">
          <label>Email address<input name="email" type="email" autocomplete="email" placeholder="you@organization.org" [(ngModel)]="email" required [readOnly]="sent"></label>
          @if (sent) {
            <label>One-time verification code<input name="code" inputmode="numeric" autocomplete="one-time-code" placeholder="Enter your code" [(ngModel)]="code" required maxlength="12" autofocus></label>
          }
          <ion-button type="submit" expand="block" [disabled]="busy || (!sent && resendSeconds > 0)">{{ busy ? 'Please wait…' : sent ? 'Verify & sign in →' : resendSeconds > 0 ? 'Send again in ' + resendSeconds + 's' : 'Send sign-in code →' }}</ion-button>
        </form>
        @if (sent) { <button class="text-button" (click)="reset()" [disabled]="busy">Use another email</button><button class="text-button" (click)="requestCode()" [disabled]="busy || resendSeconds > 0">{{ resendSeconds > 0 ? 'Resend in ' + resendSeconds + 's' : 'Resend code' }}</button><p class="small muted">For your security, codes allow up to five verification attempts.</p> }
        <p class="security-note">♧ Password-free, secure access.<br>A one-time code will be sent to your staff email.</p>
        <div class="login-help">Looking to check in? <span>Please use your site's kiosk.</span></div>
      </section>
    </div>`
})
export class LoginComponent extends PageState implements OnDestroy {
  api = inject(Api); router = inject(Router);
  email = ''; code = ''; sent = false; resendSeconds = 0;
  private timer: ReturnType<typeof setInterval> | undefined;
  constructor() { super(); this.error = inject(ActivatedRoute).snapshot.queryParamMap.get('error') || ''; }
  ngOnDestroy(): void { clearInterval(this.timer); }
  submit(): void {
    if (!this.sent) { this.requestCode(); return; }
    void this.run(async () => {
      const user = await this.api.request<User>('/auth/verify', 'POST', { email: this.email.trim(), code: this.code.trim() });
      this.api.user.set(user); await this.router.navigateByUrl('/dashboard');
    });
  }
  requestCode(): void {
    if (this.resendSeconds > 0) return;
    void this.run(async () => {
      const result = await this.api.request<{ message: string }>('/auth/request', 'POST', { email: this.email.trim() });
      this.sent = true; this.notice = result.message; this.resendSeconds = 60;
      clearInterval(this.timer);
      this.timer = setInterval(() => { this.resendSeconds--; if (this.resendSeconds <= 0) clearInterval(this.timer); }, 1000);
    });
  }
  reset(): void { this.sent = false; this.code = ''; this.error = ''; this.notice = ''; }
}
