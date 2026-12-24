export type Role = 'admin' | 'manager';
export interface User { id: number; name: string; email: string; role: Role; }
export interface Staff extends User { is_active: boolean; }
export interface Site { id: number; name: string; state: string; zip: string; city: string; address: string; time_zone: string; is_active: boolean; demo_dataset?: string | null; }
export type SiteInput = Omit<Site, 'id' | 'is_active' | 'demo_dataset'>;
export interface DemoStatus {
  dataset_id: string; start: string; end: string;
  sites: number; visitors: number; visits: number;
  available_sites: number; available_visitors: number; available_visits: number;
}
export function isDemoSite(site: Pick<Site, 'name' | 'demo_dataset'>): boolean {
  return !!site.demo_dataset || site.name.startsWith('[DEMO CA]');
}
export interface Schedule { id?: number; day_of_week: number; start_at: string; end_at: string; }
export interface Visitor { id: number; name: string; email: string; event_id: number | null; }
export interface Session { id: number; token: string; site_name: string; day: string; visited: number; registered: number; }
export interface KioskSession extends Omit<Session, 'token'> { active: boolean; }
export interface KioskVisitor { id: number; name: string; checked_in: boolean; }
export interface CheckIn { message: string; visited: number; registered: number; }
export interface Report {
  total_visits: number; unique_visitors: number;
  sites: { site_id: number; site_name: string; visits: number; unique_visitors: number; registered: number }[];
  daily: { date: string; visits: number }[];
  visits: { id: number; timestamp: string; visitor_name: string; site_name: string }[];
}
