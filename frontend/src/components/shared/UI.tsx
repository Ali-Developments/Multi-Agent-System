import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ApiError } from '../../lib/api';

export const human = (value?: string | null) => (value || 'Pending').replaceAll('_', ' ');
export const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please retry.';
export async function optional<T>(promise: Promise<T>): Promise<T | null> {
  try { return await promise; } catch (e) { if (e instanceof ApiError && e.status === 404) return null; throw e; }
}
export function Heading({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return <header className="page-heading"><p className="eyebrow">{eyebrow}</p><h1>{title}</h1>{children && <div className="muted">{children}</div>}</header>;
}
export function Badge({ children }: { children: ReactNode }) { return <span className="status-badge">{children}</span>; }
export function EmptySession() { return <section className="empty-state"><h1>Your next project starts here.</h1><p>Choose a real codebase and a validated scenario to meet your team.</p><Link className="button primary" to="/projects">Explore projects</Link></section>; }
export function ErrorNotice({ error }: { error: unknown }) { return error ? <p className="notice error" role="alert">{message(error)}</p> : null; }
