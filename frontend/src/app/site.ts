import { Component, inject, OnInit } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/standalone';
import { Api, PageState } from './api';
import { Site, Visitor, Schedule, Session } from './models';

@Component({
  standalone: true, imports: [FormsModule, RouterLink, IonButton, DatePipe],
  template: `
    <div class="page">
      <a class="back-link" routerLink="/dashboard">← All sites</a>
      <div class="page-heading"><div><span class="eyebrow">SITE WORKSPACE</span><h1>{{ site?.name || 'Site workspace' }}</h1><p class="muted">{{ site?.address }} · {{ site?.city }}, {{ site?.state }} {{ site?.zip }}</p></div><a class="button secondary" routerLink="/reports" [queryParams]="{site_id: id}">▥ Site reports</a></div>
      @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
      @if (notice) { <div class="alert success" role="status">{{ notice }}</div> }
      <div class="site-overview">
        <section class="session-banner"><div><span class="eyebrow">WELCOME YOUR VISITORS</span><h2>{{ session ? 'Your session is open' : 'Ready to open the doors?' }}</h2><p>{{ session ? 'Open the public kiosk for visitors to check in.' : "Activate today's session, then open the public kiosk." }}<br>No visitor account or sign-in needed.</p></div>
          <div class="session-actions">
            @if (session) {
              <span class="badge">{{ session.visited }} / {{ session.registered }} checked in</span>
              <p>{{ session.day | date:'mediumDate' }}</p>
              <button class="button light" (click)="openKiosk()" [disabled]="busy">Open kiosk ↗</button>
              <button class="text-button light-text" (click)="closeSession()" [disabled]="busy">Close session</button>
            } @else {
              <button class="button light" (click)="activate()" [disabled]="busy || !site?.is_active">{{ busy ? 'Please wait…' : 'Activate session →' }}</button>
              @if (site && !site.is_active) { <p>This site is inactive. Contact an administrator before starting a session.</p> }
            }
          </div>
        </section>
      </div>
      <div class="tabs" role="tablist" aria-label="Site tools"><button role="tab" [attr.aria-selected]="tab === 'visitors'" [class.active]="tab === 'visitors'" (click)="tab = 'visitors'">♙ Visitors</button><button role="tab" [attr.aria-selected]="tab === 'schedules'" [class.active]="tab === 'schedules'" (click)="tab = 'schedules'">◷ Schedules</button></div>
      @if (tab === 'visitors') {
        <div class="section-heading"><div><h2>Visitor directory <span class="count-badge">{{ visitors.length }}</span></h2><p class="muted">Your registered visitors, all in one place.</p></div><button class="button" (click)="editVisitor()" [disabled]="busy">＋ Add visitor</button></div>
        <section class="import-card card"><span class="icon-tile teal">⇧</span><div><h3>Bring your visitor list</h3><p class="muted">Download the Excel template, fill it out, and upload your .xlsx file.</p></div><div class="import-actions"><button class="button secondary" (click)="template()" [disabled]="busy">↓ Excel template</button><label class="button upload-button" [class.disabled]="busy">⇧ Upload Excel<input type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" (change)="upload($event)" [disabled]="busy" aria-label="Upload visitors Excel file"></label></div></section>
        <section class="card section-card"><div class="table-toolbar"><label class="search-label"><span class="sr-only">Search visitors</span><input type="search" placeholder="Search visitors by name or email…" [(ngModel)]="query" (ngModelChange)="searchVisitors()"></label><span class="muted small">{{ busy ? 'Working…' : visitors.length + ' visitors' }}</span></div>
          <div class="table-wrap"><table><thead><tr><th>Visitor</th><th>Email</th><th>Actions</th></tr></thead><tbody>
            @for (visitor of visitors; track visitor.id) { <tr><td><div class="person-cell"><span class="avatar soft">{{ visitor.name.slice(0, 1) }}</span>{{ visitor.name }}</div></td><td>{{ visitor.email || '—' }}</td><td class="nowrap"><button class="text-button" (click)="editVisitor(visitor)" [disabled]="busy">Edit</button><button class="text-button danger" (click)="deleteVisitor(visitor)" [disabled]="busy">Remove</button></td></tr> }
            @empty { <tr><td colspan="3"><div class="empty-state"><h3>{{ busy ? 'Loading visitors…' : 'No visitors found' }}</h3><p>Add a visitor, upload a list, or try another search.</p></div></td></tr> }
          </tbody></table></div>
        </section>
      } @else {
        <section class="card section-card"><div class="section-heading"><div><h2>Weekly schedule</h2><p class="muted">All times are local to {{ site?.time_zone }}. Enable a day and set its hours.</p></div></div>
          @if (api.user()?.role !== 'admin') { <p class="muted small">Schedules are managed by an administrator. You have view-only access.</p> }
          <form (ngSubmit)="saveSchedules()"><div class="schedule-list">
            @for (day of days; track $index; let i = $index) {
              <div class="schedule-row"><label class="checkbox-label"><input type="checkbox" [name]="'enabled' + i" [(ngModel)]="day.enabled" [disabled]="api.user()?.role !== 'admin' || busy"><strong>{{ day.name }}</strong></label><label><span class="small muted">Opening time</span><input type="time" [name]="'start' + i" [(ngModel)]="day.start_at" [required]="day.enabled" [disabled]="!day.enabled || api.user()?.role !== 'admin' || busy"></label><span class="muted schedule-to">to</span><label><span class="small muted">Closing time</span><input type="time" [name]="'end' + i" [(ngModel)]="day.end_at" [required]="day.enabled" [disabled]="!day.enabled || api.user()?.role !== 'admin' || busy"></label><span class="badge" [class.inactive]="!day.enabled">{{ day.enabled ? 'Open' : 'Closed' }}</span></div>
            }
          </div>@if (api.user()?.role === 'admin') { <div class="modal-actions"><ion-button type="submit" [disabled]="busy">Save schedule</ion-button></div> }</form>
        </section>
      }
      @if (visitorForm) {
        <div class="modal-backdrop"><section class="modal card" role="dialog" aria-modal="true" aria-labelledby="visitor-title"><div class="section-heading"><h2 id="visitor-title">{{ editingVisitorId ? 'Edit visitor' : 'Add visitor' }}</h2><button class="icon-button" aria-label="Close" (click)="visitorForm = null" [disabled]="busy">✕</button></div>
          @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
          <form (ngSubmit)="saveVisitor()"><label>Full name<input name="name" [(ngModel)]="visitorForm.name" required maxlength="200"></label><label>Email address<input name="email" type="email" [(ngModel)]="visitorForm.email" placeholder="Optional"></label><div class="modal-actions"><button class="button secondary" type="button" (click)="visitorForm = null" [disabled]="busy">Cancel</button><ion-button type="submit" [disabled]="busy">Save visitor</ion-button></div></form>
        </section></div>
      }
    </div>`
})
export class SiteComponent extends PageState implements OnInit {
  api = inject(Api); route = inject(ActivatedRoute); router = inject(Router);
  id = Number(this.route.snapshot.paramMap.get('id'));
  site: Site | undefined; visitors: Visitor[] = []; session: Session | null = null;
  tab: 'visitors' | 'schedules' = 'visitors'; query = '';
  visitorForm: { name: string; email: string } | null = null; editingVisitorId: number | null = null;
  days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map(name => ({ name, enabled: false, start_at: '09:00', end_at: '17:00' }));
  private searchVersion = 0;
  ngOnInit(): void {
    void this.run(async () => {
      const [sites, visitors, schedules] = await Promise.all([this.api.request<Site[]>('/sites'), this.api.request<Visitor[]>(`/sites/${this.id}/visitors?q=`), this.api.request<Schedule[]>(`/sites/${this.id}/schedules`)]);
      this.site = sites.find(s => s.id === this.id);
      if (!this.site) throw new Error('This site is not available to your account.');
      this.visitors = visitors;
      for (const schedule of schedules) { const day = this.days[schedule.day_of_week]; if (day) Object.assign(day, { enabled: true, start_at: schedule.start_at, end_at: schedule.end_at }); }
    });
  }
  searchVisitors(): void {
    const version = ++this.searchVersion;
    setTimeout(() => {
      if (version !== this.searchVersion) return;
      this.error = '';
      void this.api.request<Visitor[]>(`/sites/${this.id}/visitors?q=${encodeURIComponent(this.query)}`)
        .then(visitors => { if (version === this.searchVersion) this.visitors = visitors; })
        .catch((error: unknown) => { if (version === this.searchVersion) this.error = error instanceof Error ? error.message : String(error); });
    }, 250);
  }
  async refreshVisitors(): Promise<void> {
    ++this.searchVersion;
    this.visitors = await this.api.request<Visitor[]>(`/sites/${this.id}/visitors?q=${encodeURIComponent(this.query)}`);
  }
  editVisitor(visitor?: Visitor): void { this.error = ''; this.editingVisitorId = visitor?.id ?? null; this.visitorForm = { name: visitor?.name ?? '', email: visitor?.email ?? '' }; }
  saveVisitor(): void {
    void this.run(async () => {
      if (!this.visitorForm) return;
      await this.api.request(this.editingVisitorId ? `/visitors/${this.editingVisitorId}` : `/sites/${this.id}/visitors`, this.editingVisitorId ? 'PUT' : 'POST', this.visitorForm);
      await this.refreshVisitors(); this.visitorForm = null; this.notice = 'Visitor saved.';
    });
  }
  deleteVisitor(visitor: Visitor): void {
    if (!confirm(`Remove ${visitor.name} from the visitor directory? Past visits will be preserved.`)) return;
    void this.run(async () => { await this.api.request(`/visitors/${visitor.id}`, 'DELETE'); await this.refreshVisitors(); this.notice = 'Visitor removed.'; });
  }
  template(): void { void this.run(async () => { await this.api.download(`/sites/${this.id}/visitors/template`, 'visitors-template.xlsx'); }); }
  upload(event: Event): void {
    const input = event.target as HTMLInputElement; const file = input.files?.[0]; if (!file) return;
    void this.run(async () => {
      if (!file.name.toLowerCase().endsWith('.xlsx')) throw new Error('Select an Excel .xlsx file using the supplied template.');
      const data = new FormData(); data.append('file', file);
      const result = await this.api.request<{ imported: number }>(`/sites/${this.id}/visitors/import`, 'POST', data);
      await this.refreshVisitors(); this.notice = `${result.imported} visitors imported successfully.`;
    }).finally(() => { input.value = ''; });
  }
  saveSchedules(): void {
    if (this.api.user()?.role !== 'admin') return;
    void this.run(async () => {
      const schedules = this.days.flatMap((day, index) => day.enabled ? [{ day_of_week: index, start_at: day.start_at, end_at: day.end_at }] : []);
      if (schedules.some(s => !s.start_at || !s.end_at || s.end_at <= s.start_at)) throw new Error('Each enabled day needs a closing time later than its opening time.');
      await this.api.request(`/sites/${this.id}/schedules`, 'PUT', { schedules }); this.notice = 'Weekly schedule updated.';
    });
  }
  activate(): void { void this.run(async () => { this.session = await this.api.request<Session>(`/sites/${this.id}/sessions`, 'POST'); this.notice = 'Session activated. Open the kiosk on the visitor-facing device.'; }); }
  openKiosk(): void {
    void this.run(async () => {
      if (!this.session) return;
      const token = this.session.token;
      await this.api.request('/auth/logout', 'POST');
      this.api.user.set(null);
      await this.router.navigate(['/kiosk', token]);
    });
  }
  closeSession(): void {
    if (!this.session || !confirm('Close this session? Its public kiosk will stop accepting check-ins.')) return;
    void this.run(async () => { await this.api.request(`/sessions/${this.session!.id}/close`, 'POST'); this.session = null; this.notice = 'Session closed.'; });
  }
}
