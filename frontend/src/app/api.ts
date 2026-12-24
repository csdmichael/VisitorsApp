import { Injectable, signal } from '@angular/core';
import { User } from './models';

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); this.name = 'ApiError'; }
}

@Injectable({ providedIn: 'root' })
export class Api {
  readonly user = signal<User | null>(null);
  async request<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
    const multipart = body instanceof FormData;
    let response: Response;
    try {
      response = await fetch(`/api${path}`, {
        method, credentials: 'include',
        headers: body !== undefined && !multipart ? { 'Content-Type': 'application/json' } : undefined,
        body: body === undefined ? undefined : multipart ? body : JSON.stringify(body)
      });
    } catch {
      throw new Error('Unable to connect. Check your connection and try again.');
    }
    if (!response.ok) {
      const text = await response.text();
      let message = text || `Request failed (${response.status}).`;
      try {
        const error: { detail?: unknown } = JSON.parse(text);
        if (error.detail !== undefined) message = typeof error.detail === 'string' ? error.detail : JSON.stringify(error.detail);
      } catch { /* Non-JSON errors from a proxy are still displayed. */ }
      throw new ApiError(message, response.status);
    }
    if (response.status === 204) return undefined as T;
    const text = await response.text();
    return (text ? JSON.parse(text) : undefined) as T;
  }
  async me(): Promise<User> {
    const user = await this.request<User>('/auth/me');
    this.user.set(user);
    return user;
  }
  async download(path: string, filename: string): Promise<void> {
    const response = await fetch(`/api${path}`, { credentials: 'include' });
    if (!response.ok) {
      const text = await response.text();
      let message = text;
      try { const data: { detail?: string } = JSON.parse(text); message = data.detail || text; } catch { /* Preserve response. */ }
      throw new Error(message || `Download failed (${response.status}).`);
    }
    const url = URL.createObjectURL(await response.blob());
    const anchor = document.createElement('a');
    anchor.href = url; anchor.download = filename; anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

export class PageState {
  busy = false;
  error = '';
  notice = '';
  async run(action: () => Promise<void>): Promise<void> {
    if (this.busy) return;
    this.busy = true; this.error = ''; this.notice = '';
    try { await action(); }
    catch (error) { this.error = error instanceof Error ? error.message : String(error); }
    finally { this.busy = false; }
  }
}
