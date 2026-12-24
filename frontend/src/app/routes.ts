import { inject } from '@angular/core';
import { CanActivateFn, Router, Routes } from '@angular/router';
import { Api } from './api';

const staffGuard: CanActivateFn = async () => {
  const api = inject(Api);
  const router = inject(Router);
  if (api.user()) return true;
  try { await api.me(); return true; }
  catch (error) { return router.createUrlTree(['/login'], { queryParams: { error: error instanceof Error ? error.message : String(error) } }); }
};
export const routes: Routes = [
  { path: 'login', loadComponent: () => import('./login').then(m => m.LoginComponent) },
  { path: 'dashboard', canActivate: [staffGuard], loadComponent: () => import('./dashboard').then(m => m.DashboardComponent) },
  { path: 'sites/:id', canActivate: [staffGuard], loadComponent: () => import('./site').then(m => m.SiteComponent) },
  { path: 'reports', canActivate: [staffGuard], loadComponent: () => import('./reports').then(m => m.ReportsComponent) },
  { path: 'kiosk/:token', loadComponent: () => import('./kiosk').then(m => m.KioskComponent) },
  { path: '', redirectTo: 'login', pathMatch: 'full' },
  { path: '**', redirectTo: 'login' }
];
