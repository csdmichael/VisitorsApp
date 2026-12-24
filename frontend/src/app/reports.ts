import { Component, inject, OnInit } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/standalone';
import { Api, PageState } from './api';
import { Site, Report, isDemoSite } from './models';

function localDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}
@Component({
  standalone: true, imports: [FormsModule, RouterLink, IonButton, DatePipe, DecimalPipe],
  template: `
    <div class="page">
      <a class="back-link" routerLink="/dashboard">← Workspace</a>
      <div class="page-heading"><div><span class="eyebrow">COMMUNITY INSIGHTS</span><h1>Every visit tells a story.</h1><p class="muted">Understand your impact, one welcome at a time.</p></div><span class="badge">{{ api.user()?.role === 'admin' ? 'All sites' : 'Your assigned sites' }}</span></div>
      @if (error) { <div class="alert error" role="alert">{{ error }}</div> }
      <form class="card report-filters" (ngSubmit)="loadReport()"><label>Start date (UTC)<input type="date" name="start" [(ngModel)]="start" required></label><label>End date (UTC)<input type="date" name="end" [(ngModel)]="end" required [min]="start"></label><label>Site<select name="site" [(ngModel)]="siteId"><option value="">All accessible sites</option>@for (site of sites; track site.id) { <option [value]="site.id">{{ site.name }}</option> }</select></label><ion-button type="submit" [disabled]="busy">{{ busy ? 'Loading…' : 'Apply filters' }}</ion-button></form>
      @if (report) {
        @if (hasDemoData) {
          <div class="alert demo-notice" role="note"><strong>Demo data — fictional attendance.</strong> These results include demo sites with real site details and synthetic visitors/visits. Demo attendance is not organizational performance; totals may combine demo and real data.</div>
        }
        <div class="stat-grid"><section class="card stat-card"><span class="muted">Total visits</span><strong>{{ report.total_visits | number }}</strong><span class="stat-note">Across the selected date range</span></section><section class="card stat-card"><span class="muted">Unique visitors</span><strong>{{ report.unique_visitors | number }}</strong><span class="stat-note">People welcomed in your community</span></section><section class="card stat-card"><span class="muted">Sites in report</span><strong>{{ report.sites.length | number }}</strong><span class="stat-note">Within your authorized scope</span></section></div>
        <div class="chart-grid">
          <section class="card section-card"><div class="section-heading"><div><h2>Visits over time</h2><p class="muted">{{ appliedStart | date:'mediumDate' }} – {{ appliedEnd | date:'mediumDate' }}</p></div><span class="chart-legend">● Visits</span></div>
            @if (report.daily.length) {
              <div class="trend-chart" role="img" [attr.aria-label]="'Daily visitor chart, ' + report.total_visits + ' total visits. Details in the daily data below.'">
                <div class="chart-y"><span>{{ maxDaily }}</span><span>{{ maxDaily / 2 | number:'1.0-0' }}</span><span>0</span></div>
                <div class="chart-bars">@for (day of report.daily; track day.date) { <div class="chart-column" [title]="day.date + ': ' + day.visits + ' visits'"><div class="chart-bar" [style.height.%]="day.visits / maxDaily * 100"></div></div> }</div>
              </div><div class="chart-axis"><span>{{ report.daily[0].date | date:'MMM d' }}</span><span>{{ report.daily[report.daily.length - 1].date | date:'MMM d' }}</span></div>
              <details class="chart-details"><summary>View daily data</summary><div class="table-wrap"><table><thead><tr><th>Date</th><th>Visits</th></tr></thead><tbody>@for (day of report.daily; track day.date) { <tr><td>{{ day.date | date:'mediumDate' }}</td><td>{{ day.visits }}</td></tr> }</tbody></table></div></details>
            } @else { <div class="empty-state">No visits during this date range.</div> }
          </section>
          <section class="card section-card"><div class="section-heading"><div><h2>Visits by site</h2><p class="muted">A snapshot of your community reach.</p></div></div><div class="site-chart">
            @for (site of report.sites; track site.site_id) { <div class="site-bar-row"><div><span>{{ site.site_name }}</span><strong>{{ site.visits | number }}</strong></div><progress [value]="site.visits" [max]="maxSite" [attr.aria-label]="site.site_name + ': ' + site.visits + ' visits'"></progress></div> } @empty { <div class="empty-state">No site data available.</div> }
          </div></section>
        </div>
        <section class="card section-card"><div class="section-heading"><div><h2>Site rollup</h2><p class="muted">Visit totals and registered visitor counts by site.</p></div></div><div class="table-wrap"><table><thead><tr><th>Site</th><th>Total visits</th><th>Unique visitors</th><th>Registered</th></tr></thead><tbody>@for (site of report.sites; track site.site_id) { <tr><td>{{ site.site_name }}</td><td>{{ site.visits | number }}</td><td>{{ site.unique_visitors | number }}</td><td>{{ site.registered | number }}</td></tr> } @empty { <tr><td colspan="4">No site totals to show.</td></tr> }</tbody></table></div></section>
        <section class="card section-card"><div class="section-heading"><div><h2>Visit history</h2><p class="muted">Returned records, up to 1,000. Times are shown in your device's time zone.</p></div><button class="button secondary" (click)="exportCsv()" [disabled]="!report.visits.length">↓ Export CSV</button></div>
          <div class="table-wrap"><table><thead><tr><th>Visitor</th><th>Site</th><th>Check-in time</th></tr></thead><tbody>@for (visit of pagedVisits; track visit.id) { <tr><td>{{ visit.visitor_name }}</td><td>{{ visit.site_name }}</td><td>{{ visit.timestamp | date:'medium' }}</td></tr> } @empty { <tr><td colspan="3"><div class="empty-state">No check-ins in this date range.</div></td></tr> }</tbody></table></div>
          <div class="pagination"><span class="muted small">{{ report.visits.length }} records · Page {{ page }} of {{ pageCount }}</span><div><button class="button secondary" (click)="page = page - 1" [disabled]="page === 1">← Previous</button><button class="button secondary" (click)="page = page + 1" [disabled]="page >= pageCount">Next →</button></div></div>
        </section>
      } @else { <div class="empty-state" role="status">{{ busy ? 'Loading your community insights…' : 'Select a date range to view reports.' }}</div> }
    </div>`
})
export class ReportsComponent extends PageState implements OnInit {
  api = inject(Api); route = inject(ActivatedRoute);
  sites: Site[] = []; report: Report | null = null;
  end = localDate(new Date()); start = localDate(new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  appliedStart = ''; appliedEnd = ''; siteId = this.route.snapshot.queryParamMap.get('site_id') || ''; page = 1;
  get maxDaily(): number { return Math.max(1, ...(this.report?.daily.map(d => d.visits) || [])); }
  get maxSite(): number { return Math.max(1, ...(this.report?.sites.map(s => s.visits) || [])); }
  get pageCount(): number { return Math.max(1, Math.ceil((this.report?.visits.length || 0) / 25)); }
  get pagedVisits(): Report['visits'] { return this.report?.visits.slice((this.page - 1) * 25, this.page * 25) || []; }
  get hasDemoData(): boolean {
    if (!this.report) return false;
    return this.report.sites.some(row => isDemoSite({ name: row.site_name }) || this.sites.some(site => site.id === row.site_id && isDemoSite(site)))
      || this.report.visits.some(row => isDemoSite({ name: row.site_name }) || this.sites.some(site => site.name === row.site_name && isDemoSite(site)));
  }
  ngOnInit(): void { void this.run(async () => { this.sites = await this.api.request<Site[]>('/sites'); if (this.siteId && !this.sites.some(s => String(s.id) === this.siteId)) this.siteId = ''; await this.fetchReport(); }); }
  loadReport(): void { void this.run(() => this.fetchReport()); }
  async fetchReport(): Promise<void> {
    if (!this.start || !this.end || this.start > this.end) throw new Error('Choose a valid date range with the end on or after the start.');
    const params = new URLSearchParams({ start: this.start, end: this.end });
    if (this.siteId) params.set('site_id', this.siteId);
    this.report = await this.api.request<Report>(`/reports?${params}`);
    this.appliedStart = this.start; this.appliedEnd = this.end; this.page = 1;
  }
  exportCsv(): void {
    if (!this.report) return;
    const cell = (value: string): string => `"${(/^[=+\-@\t\r]/.test(value) ? "'" : '') + value.replaceAll('"', '""')}"`;
    const header = this.hasDemoData ? [['Demo data notice', 'Includes fictional attendance; not organizational performance. Totals may combine demo and real data.', '']] : [];
    const csv = [...header, ['Visitor', 'Site', 'Timestamp'], ...this.report.visits.map(v => [v.visitor_name, v.site_name, v.timestamp])].map(row => row.map(cell).join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = `visits-${this.appliedStart}-${this.appliedEnd}.csv`; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
