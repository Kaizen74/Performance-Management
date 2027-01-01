/**
 * Every call to the server goes through here, so that each one names the
 * workspace it is for and failures read the same everywhere.
 */

const NO_ANSWER = 'The app server did not respond. Check that the backend is running.';

let workspace: string | null = null;
let onSignedOut: () => void = () => {};

export function nameWorkspace(id: string | null) {
  workspace = id;
}

export function whenSignedOut(action: () => void) {
  onSignedOut = action;
}

type Options = { method?: 'GET' | 'POST' | 'PUT' | 'DELETE'; json?: unknown; form?: FormData };

async function send(path: string, { method = 'GET', json, form }: Options): Promise<Response> {
  const headers: Record<string, string> = {};
  if (workspace) headers['X-Workspace'] = workspace;
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { method, headers, body: form ?? (json === undefined ? undefined : JSON.stringify(json)) });
  } catch {
    throw new Error(NO_ANSWER);
  }
  if (response.ok) return response;
  const detail = (await response.json().catch(() => null))?.detail;
  if (response.status === 401 && !path.startsWith('/session')) onSignedOut();
  throw new Error(typeof detail === 'string' ? detail : response.status >= 502 ? NO_ANSWER : 'That did not work. Please try again.');
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  return (await send(path, options)).json();
}

/** Address for a download link, which cannot carry a header. */
export function apiLink(path: string): string {
  return `/api${path}${path.includes('?') ? '&' : '?'}workspace=${workspace ?? ''}`;
}

/** Ask the server for a file and save it. */
export async function apiDownload(path: string, name: string, options: Options = {}) {
  const url = URL.createObjectURL(await (await send(path, options)).blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export const message = (error: unknown) => (error instanceof Error ? error.message : 'That did not work. Please try again.');
