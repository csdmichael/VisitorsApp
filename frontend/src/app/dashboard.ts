import { Component, inject, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/standalone';
import { Api, PageState } from './api';
import { Site, SiteInput, Staff, Role, DemoStatus, isDemoSite } from './models';

@Component({
  standalone: true, imports: [FormsModule, RouterLink, IonButton],
  template: `
    <div class="page">
      <div class="page-heading"><div><span class="eyebrow">YOUR COMMUNITY WORKSPACE</span><h1>Hello, {{ api.user()?.name }} <span class="wave">✦</span></h1><p class="muted">Everything you need to keep your community moving.</p></div><a class="button secondary" routerLink="/reports">▥ View reports</a></div>
      @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
      @if (notice) { <div class="alert success" role="status">{{ notice }}</div> }
      @if (api.user()?.role === 'admin') {
        <section class="card section-card" aria-labelledby="demo-title">
          <div class="section-heading"><div><h2 id="demo-title">California food assistance demo <span class="badge demo">Demo</span></h2><p class="muted">Real site details; fictional registered visitors and historical attendance. Synthetic attendance is for demonstration only, not organizational performance.</p></div></div>
          @if (demoStatus) {
            <p>Loaded: {{ demoStatus.sites }} sites · {{ demoStatus.visitors }} visitors · {{ demoStatus.visits }} visits.</p>
            <p class="muted">Available: {{ demoStatus.available_sites }} sites · {{ demoStatus.available_visitors }} visitors · {{ demoStatus.available_visits }} visits. Historical date range (UTC): {{ demoStatus.start }} – {{ demoStatus.end }}.</p>
          }
          <div class="modal-actions"><button class="button" (click)="loadDemo()" [disabled]="busy || !demoStatus">Load demo data</button><button class="button secondary danger" (click)="clearDemo()" [disabled]="busy || !demoStatus || !demoStatus.sites">Clear demo data</button></div>
        </section>
        <div class="action-grid">
          <button class="action-card" (click)="editSite()" [disabled]="busy"><span class="icon-tile blue">＋</span><h3>Create sites</h3><p>Add a new place to welcome your community.</p><span class="action-link">Create a site →</span></button>
          <button class="action-card" (click)="showStaff = !showStaff" [disabled]="busy"><span class="icon-tile violet">♙</span><h3>Manage staff</h3><p>Manage administrators and assign site managers.</p><span class="action-link">{{ showStaff ? 'Hide staff' : 'Manage your team' }} →</span></button>
          <button class="action-card" (click)="focusSites()"><span class="icon-tile teal">⌖</span><h3>Pick a site</h3><p>Open a site to manage visitors and check-ins.</p><span class="action-link">Explore your sites →</span></button>
        </div>
      }
      @if (showStaff && api.user()?.role === 'admin') {
        <section class="card section-card"><div class="section-heading"><div><h2>Your team</h2><p class="muted">Staff access is enforced by the server.</p></div><button class="button" (click)="editStaff()" [disabled]="busy">＋ Add staff</button></div>
          <div class="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead><tbody>
            @for (person of staff; track person.id) { <tr><td>{{ person.name }}</td><td>{{ person.email }}</td><td>{{ person.role }}</td><td><span class="badge" [class.inactive]="!person.is_active">{{ person.is_active ? 'Active' : 'Inactive' }}</span></td><td><button class="text-button" (click)="editStaff(person)" [disabled]="busy">Edit</button></td></tr> }
            @empty { <tr><td colspan="5">No staff found.</td></tr> }
          </tbody></table></div>
        </section>
      }
      <section id="sites"><div class="section-heading"><div><h2>{{ api.user()?.role === 'admin' ? 'Your sites' : 'Pick your site' }} <span class="count-badge">{{ sites.length }}</span></h2><p class="muted">Choose a site to get started.</p></div><label class="search-label"><span class="sr-only">Search sites</span><input type="search" placeholder="Search sites…" [(ngModel)]="query"></label></div>
        @if (busy && !sites.length) { <div class="empty-state" role="status">Loading your workspace…</div> }
        <div class="site-grid">
          @for (site of filteredSites; track site.id) {
            <article class="card site-card"><div class="site-card-top"><span class="icon-tile">⌖</span>@if (isDemoSite(site)) { <span class="badge demo">Demo</span> }<span class="badge" [class.inactive]="!site.is_active">{{ site.is_active ? 'Active' : 'Inactive' }}</span></div>
              <h3>{{ site.name }}</h3><p class="muted">{{ site.address }}<br>{{ site.city }}, {{ site.state }} {{ site.zip }}</p><p class="site-zone">◷ {{ site.time_zone }}</p>
              <div class="site-card-actions"><a class="button" [routerLink]="['/sites', site.id]">Open site →</a>
                @if (api.user()?.role === 'admin') { <button class="text-button" (click)="editSite(site)" [disabled]="busy">Edit</button><button class="text-button" (click)="assign(site)" [disabled]="busy">Assign managers</button> }
              </div>
              @if (api.user()?.role === 'admin' && site.is_active) { <button class="text-button danger small" (click)="deleteSite(site)" [disabled]="busy">Deactivate site</button> }
            </article>
          } @empty { @if (!busy) { <div class="empty-state"><span class="icon-tile">⌖</span><h3>No sites to show</h3><p>{{ query ? 'Try a different search.' : 'Sites assigned to you will appear here.' }}</p></div> } }
        </div>
      </section>
      @if (siteForm) {
        <div class="modal-backdrop"><section class="modal card" role="dialog" aria-modal="true" aria-labelledby="site-title"><div class="section-heading"><h2 id="site-title">{{ editingSiteId ? 'Edit site' : 'Create a site' }}</h2><button class="icon-button" aria-label="Close" (click)="siteForm = null" [disabled]="busy">✕</button></div>
          @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
          <form (ngSubmit)="saveSite()"><label>Site name<input name="name" [(ngModel)]="siteForm.name" required maxlength="200"></label><label>Street address<input name="address" [(ngModel)]="siteForm.address" required></label>
            <div class="form-grid"><label>City<input name="city" [(ngModel)]="siteForm.city" required></label><label>State<input name="state" [(ngModel)]="siteForm.state" required maxlength="50"></label><label>ZIP code<input name="zip" [(ngModel)]="siteForm.zip" required autocomplete="postal-code"></label><label>Time zone<input name="zone" [(ngModel)]="siteForm.time_zone" required placeholder="America/Los_Angeles"></label></div>
            <div class="modal-actions"><button type="button" class="button secondary" (click)="siteForm = null" [disabled]="busy">Cancel</button><ion-button type="submit" [disabled]="busy">{{ busy ? 'Saving…' : 'Save site' }}</ion-button></div>
          </form></section></div>
      }
      @if (staffForm) {
        <div class="modal-backdrop"><section class="modal card" role="dialog" aria-modal="true" aria-labelledby="staff-title"><div class="section-heading"><h2 id="staff-title">{{ editingStaffId ? 'Edit staff member' : 'Add staff member' }}</h2><button class="icon-button" aria-label="Close" (click)="staffForm = null" [disabled]="busy">✕</button></div>
          @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
          <form (ngSubmit)="saveStaff()"><label>Full name<input name="name" [(ngModel)]="staffForm.name" required></label><label>Email address<input name="email" type="email" [(ngModel)]="staffForm.email" required></label><label>Role<select name="role" [(ngModel)]="staffForm.role"><option value="manager">Manager</option><option value="admin">Administrator</option></select></label>
            @if (editingStaffId) { <label class="checkbox-label"><input name="active" type="checkbox" [(ngModel)]="staffForm.is_active"> Active staff member</label><p class="muted small">Deactivate to remove staff access without deleting their history.</p> }
            <div class="modal-actions"><button class="button secondary" type="button" (click)="staffForm = null" [disabled]="busy">Cancel</button><ion-button type="submit" [disabled]="busy">Save staff</ion-button></div>
          </form></section></div>
      }
      @if (assigningSite) {
        <div class="modal-backdrop"><section class="modal card" role="dialog" aria-modal="true" aria-labelledby="managers-title"><div class="section-heading"><h2 id="managers-title">Assign managers</h2><button class="icon-button" aria-label="Close" (click)="assigningSite = null" [disabled]="busy">✕</button></div><p class="muted">{{ assigningSite.name }} · Select one or more managers.</p>
          @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
          <div class="manager-list">@for (person of managers; track person.id) { <label class="checkbox-label manager-option"><input type="checkbox" [checked]="managerIds.includes(person.id)" (change)="toggleManager(person.id)" [disabled]="busy"><span>{{ person.name }}<small>{{ person.email }}</small></span></label> } @empty { <p>No active managers. Add a manager to your team first.</p> }</div>
          <div class="modal-actions"><button class="button secondary" (click)="assigningSite = null" [disabled]="busy">Cancel</button><ion-button (click)="saveManagers()" [disabled]="busy">Save assignments</ion-button></div>
        </section></div>
      }
    </div>`
})
export class DashboardComponent extends PageState implements OnInit {
  api = inject(Api);
  sites: Site[] = []; staff: Staff[] = []; query = ''; showStaff = false;
  siteForm: SiteInput | null = null; editingSiteId: number | null = null;
  staffForm: { name: string; email: string; role: Role; is_active: boolean } | null = null;
  editingStaffId: number | null = null;
  assigningSite: Site | null = null; managerIds: number[] = [];
  demoStatus: DemoStatus | null = null;
  isDemoSite = isDemoSite;
  get filteredSites(): Site[] { const q = this.query.toLowerCase(); return this.sites.filter(s => `${s.name} ${s.city} ${s.state}`.toLowerCase().includes(q)); }
  get managers(): Staff[] { return this.staff.filter(s => s.role === 'manager' && s.is_active); }
  ngOnInit(): void { void this.run(() => this.load()); }
  async load(): Promise<void> {
    const admin = this.api.user()?.role === 'admin';
    const [sites, staff] = await Promise.all([
      this.api.request<Site[]>('/sites'),
      admin ? this.api.request<Staff[]>('/staff') : Promise.resolve([])
    ]);
    this.sites = sites; this.staff = staff;
    this.demoStatus = null;
    if (admin) this.demoStatus = await this.api.request<DemoStatus>('/demo');
  }
  loadDemo(): void {
    if (this.api.user()?.role !== 'admin') return;
    void this.run(async () => {
      const result = await this.api.request<DemoStatus & { message: string }>('/demo/load', 'POST');
      await this.load(); this.notice = result.message;
    });
  }
  clearDemo(): void {
    if (this.api.user()?.role !== 'admin' || this.busy) return;
    if (!confirm('Permanently remove ONLY tagged demo sites and all their child visitors, sessions, and visits? Staff and untagged real data will be retained. This cannot be undone.')) return;
    void this.run(async () => {
      const result = await this.api.request<{ message: string; sites_removed: number }>('/demo/clear', 'POST', { confirmation: 'CLEAR DEMO DATA' });
      await this.load(); this.notice = `${result.message} (${result.sites_removed} sites removed.)`;
    });
  }
  focusSites(): void { document.getElementById('sites')?.scrollIntoView({ behavior: 'smooth' }); }
  editSite(site?: Site): void {
    this.error = ''; this.editingSiteId = site?.id ?? null;
    this.siteForm = site ? { name: site.name, state: site.state, zip: site.zip, city: site.city, address: site.address, time_zone: site.time_zone } : { name: '', state: '', zip: '', city: '', address: '', time_zone: 'America/Los_Angeles' };
  }
  saveSite(): void {
    void this.run(async () => {
      if (!this.siteForm) return;
      try { new Intl.DateTimeFormat('en-US', { timeZone: this.siteForm.time_zone }); } catch { throw new Error('Enter a valid IANA time zone, for example America/Los_Angeles.'); }
      await this.api.request(this.editingSiteId ? `/sites/${this.editingSiteId}` : '/sites', this.editingSiteId ? 'PUT' : 'POST', this.siteForm);
      await this.load(); this.siteForm = null; this.notice = 'Site saved.';
    });
  }
  deleteSite(site: Site): void {
    if (!confirm(`Deactivate ${site.name}? Historical reports will be preserved.`)) return;
    void this.run(async () => { await this.api.request(`/sites/${site.id}`, 'DELETE'); await this.load(); this.notice = 'Site deactivated.'; });
  }
  editStaff(person?: Staff): void {
    this.error = ''; this.editingStaffId = person?.id ?? null;
    this.staffForm = person ? { name: person.name, email: person.email, role: person.role, is_active: person.is_active } : { name: '', email: '', role: 'manager', is_active: true };
  }
  saveStaff(): void {
    void this.run(async () => {
      if (!this.staffForm) return;
      const { name, email, role, is_active } = this.staffForm;
      await this.api.request(this.editingStaffId ? `/staff/${this.editingStaffId}` : '/staff', this.editingStaffId ? 'PUT' : 'POST', this.editingStaffId ? { name, email, role, is_active } : { name, email, role });
      await this.load(); this.staffForm = null; this.notice = 'Staff member saved.';
    });
  }
  assign(site: Site): void {
    void this.run(async () => {
      const people = await this.api.request<Staff[]>(`/sites/${site.id}/managers`);
      this.managerIds = people.map(p => p.id); this.assigningSite = site;
    });
  }
  toggleManager(id: number): void { this.managerIds = this.managerIds.includes(id) ? this.managerIds.filter(m => m !== id) : [...this.managerIds, id]; }
  saveManagers(): void {
    void this.run(async () => {
      if (!this.assigningSite) return;
      await this.api.request(`/sites/${this.assigningSite.id}/managers`, 'PUT', { manager_ids: this.managerIds });
      this.assigningSite = null; this.notice = 'Manager assignments updated.';
    });
  }
}
