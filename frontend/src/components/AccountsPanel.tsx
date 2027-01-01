import { FormEvent, useCallback, useEffect, useState } from 'react';
import { useSession } from '../contexts/SessionContext';
import { api, message } from '../lib/api';
import { Button, CARD, Field, Problem, Select } from './ui';

interface AccountList {
  accounts: Array<{
    username: string;
    admin: boolean;
    access: Array<{ workspaceId: string; role: 'editor' | 'manager'; manager: string }>;
  }>;
  workspaces: Array<{ id: string; name: string }>;
}

interface NewPassword {
  username: string;
  temporaryPassword: string;
}

const EMPTY = { username: '', workspaceId: '', role: 'manager', manager: '', admin: false };

/** Administrators add people, decide what they see, and manage workspaces. */
export function AccountsPanel({ onClose }: { onClose: () => void }) {
  const { session, refresh } = useSession();
  const alone = !!session?.laptop;
  const [list, setList] = useState<AccountList | null>(null);
  const [issued, setIssued] = useState<NewPassword | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [person, setPerson] = useState(EMPTY);
  const [workspaceName, setWorkspaceName] = useState('');

  const load = useCallback(async () => setList(await api<AccountList>('/accounts')), []);
  useEffect(() => {
    load().catch((error) => setProblem(message(error)));
  }, [load]);

  /** Do one thing, then show the up-to-date lists. */
  const act = async (action: () => Promise<unknown>) => {
    setProblem(null);
    setIssued(null);
    try {
      await action();
      await Promise.all([load(), refresh()]);
      return true;
    } catch (error) {
      setProblem(message(error));
      return false;
    }
  };

  const addPerson = async (event: FormEvent) => {
    event.preventDefault();
    const json = { ...person, workspaceId: person.workspaceId || list?.workspaces[0]?.id };
    if (await act(async () => setIssued(await api<NewPassword>('/accounts', { method: 'POST', json })))) setPerson(EMPTY);
  };

  const addWorkspace = async (event: FormEvent) => {
    event.preventDefault();
    if (await act(() => api('/workspaces', { method: 'POST', json: { name: workspaceName } }))) setWorkspaceName('');
  };

  const changeAccess = (username: string, json: { workspaceId: string; role: string | null; manager?: string }) =>
    act(() => api(`/accounts/${encodeURIComponent(username)}/access`, { method: 'PUT', json }));

  const nameOf = (id: string) => list?.workspaces.find((w) => w.id === id)?.name ?? 'Deleted workspace';

  return (
    <div className="space-y-6" data-testid="accounts-panel">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">{alone ? 'Workspaces' : 'People and workspaces'}</h2>
          <p className="text-slate-600 mt-1 max-w-3xl">
            {alone
              ? "A workspace holds one group's strategy, goals and results. Use one for each division, so that they stay apart."
              : "Editors see everything in a workspace. Managers see only the people who name them in the goals file's Manager column. Being an administrator does not open a workspace by itself."}
          </p>
        </div>
        <Button kind="secondary" onClick={onClose}>Close</Button>
      </div>

      {problem && <Problem>{problem}</Problem>}
      {issued && (
        <div role="status" className="bg-brand-subtle border border-brand-primary rounded-lg px-4 py-3 text-sm text-slate-900">
          <p className="font-medium">Temporary password for {issued.username}</p>
          <p className="font-mono text-base my-1 select-all">{issued.temporaryPassword}</p>
          <p>Pass it on privately. It is shown only now, and they choose their own when they first sign in.</p>
        </div>
      )}

      {list && (
        <>
          {!alone && <><section className={CARD}>
            <h3 className="text-lg font-semibold text-slate-900">People</h3>
            <ul className="divide-y divide-slate-200 mt-2">
              {list.accounts.map((a) => (
                <li key={a.username} className="py-4 flex flex-wrap items-start justify-between gap-3">
                  <div className="text-sm">
                    <p className="font-medium text-slate-900">
                      {a.username}
                      {a.admin && <span className="ml-2 font-normal text-slate-600">Administrator</span>}
                    </p>
                    {a.access.length === 0 && <p className="text-slate-600">No workspace yet</p>}
                    {a.access.map((w) => (
                      <p key={w.workspaceId} className="text-slate-700">
                        {nameOf(w.workspaceId)}: {w.role === 'editor' ? 'editor' : `manager, team of ${w.manager}`}{' '}
                        <button
                          type="button"
                          className="text-brand-primary hover:underline"
                          onClick={() => changeAccess(a.username, { workspaceId: w.workspaceId, role: null })}
                          aria-label={`Remove ${a.username} from ${nameOf(w.workspaceId)}`}
                        >
                          Remove
                        </button>
                      </p>
                    ))}
                    <GiveAccess
                      workspaces={list.workspaces.filter((w) => !a.access.some((x) => x.workspaceId === w.id))}
                      username={a.username}
                      onGive={(json) => changeAccess(a.username, json)}
                    />
                  </div>
                  {a.username !== session?.account?.username && (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        kind="secondary"
                        onClick={() => act(async () =>
                          setIssued(await api<NewPassword>(`/accounts/${encodeURIComponent(a.username)}/reset`, { method: 'POST' })))}
                      >
                        New password
                      </Button>
                      <Confirm
                        label="Remove account"
                        question={`Remove ${a.username}?`}
                        onConfirm={() => act(() => api(`/accounts/${encodeURIComponent(a.username)}`, { method: 'DELETE' }))}
                      />
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </section>

          <form onSubmit={addPerson} className={CARD}>
            <h3 className="text-lg font-semibold text-slate-900 mb-4">Add a person</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Field label="Username" required value={person.username} onChange={(e) => setPerson({ ...person, username: e.target.value })} />
              <Select label="Workspace" value={person.workspaceId} onChange={(e) => setPerson({ ...person, workspaceId: e.target.value })}>
                {list.workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </Select>
              <Select label="Access" value={person.role} onChange={(e) => setPerson({ ...person, role: e.target.value })}>
                <option value="manager">Manager: own team only</option>
                <option value="editor">Editor: everything</option>
              </Select>
              {person.role === 'manager' && (
                <Field
                  label="Name in the goals file"
                  required
                  value={person.manager}
                  onChange={(e) => setPerson({ ...person, manager: e.target.value })}
                  hint="As written in the Manager column. Use codes if two managers share a name."
                />
              )}
            </div>
            <label className="flex items-center gap-2 mt-4 text-sm text-slate-700">
              <input
                type="checkbox"
                className="w-4 h-4 accent-brand-primary"
                checked={person.admin}
                onChange={(e) => setPerson({ ...person, admin: e.target.checked })}
              />
              Also an administrator, who can add people and workspaces
            </label>
            <Button type="submit" className="mt-5">Add person</Button>
          </form></>}

          <section className={CARD}>
            <h3 className="text-lg font-semibold text-slate-900">Workspaces</h3>
            <ul className="divide-y divide-slate-200 mt-2">
              {list.workspaces.map((w) => (
                <li key={w.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-sm">
                  <span className="text-slate-900">{w.name}</span>
                  <Confirm
                    label="Delete workspace"
                    question="Delete its strategy, goals, reviews and saved checks for good?"
                    onConfirm={() => act(() => api(`/workspaces/${w.id}`, { method: 'DELETE' }))}
                  />
                </li>
              ))}
            </ul>
            <form onSubmit={addWorkspace} className="flex flex-wrap items-end gap-3 mt-4">
              <div className="w-full sm:w-72">
                <Field label="New workspace" required value={workspaceName} onChange={(e) => setWorkspaceName(e.target.value)} />
              </div>
              <Button type="submit" kind="outline">Add workspace</Button>
            </form>
          </section>
        </>
      )}
    </div>
  );
}

function GiveAccess({ workspaces, username, onGive }: {
  workspaces: AccountList['workspaces'];
  username: string;
  onGive: (json: { workspaceId: string; role: string; manager: string }) => Promise<boolean>;
}) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ workspaceId: '', role: 'manager', manager: '' });
  if (!workspaces.length) return null;
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-brand-primary hover:underline mt-1">
        Give access to another workspace
      </button>
    );
  }
  return (
    <form
      className="mt-3 flex flex-wrap items-end gap-3"
      aria-label={`Access for ${username}`}
      onSubmit={async (event) => {
        event.preventDefault();
        if (await onGive({ ...form, workspaceId: form.workspaceId || workspaces[0].id })) setOpen(false);
      }}
    >
      <Select label="Workspace" value={form.workspaceId} onChange={(e) => setForm({ ...form, workspaceId: e.target.value })}>
        {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
      </Select>
      <Select label="Access" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
        <option value="manager">Manager</option>
        <option value="editor">Editor</option>
      </Select>
      {form.role === 'manager' && (
        <Field label="Name in the goals file" required value={form.manager} onChange={(e) => setForm({ ...form, manager: e.target.value })} />
      )}
      <Button type="submit" kind="outline">Give access</Button>
      <Button kind="secondary" onClick={() => setOpen(false)}>Cancel</Button>
    </form>
  );
}

/** A second click is needed for anything that cannot be undone. */
export function Confirm({ label, question, onConfirm }: { label: string; question: string; onConfirm: () => void }) {
  const [asking, setAsking] = useState(false);
  if (!asking) return <Button kind="danger" onClick={() => setAsking(true)}>{label}</Button>;
  return (
    <span className="flex flex-wrap items-center gap-2 text-sm">
      {question}
      <Button kind="danger" onClick={() => { setAsking(false); onConfirm(); }}>Yes, {label.toLowerCase()}</Button>
      <Button kind="secondary" onClick={() => setAsking(false)}>Keep</Button>
    </span>
  );
}
