import { FormEvent, useState } from 'react';
import { Session, useSession } from '../contexts/SessionContext';
import { api, message } from '../lib/api';
import { Button, CARD, Field, Problem } from './ui';

const PASSWORD_HINT = 'At least 12 characters. A short sentence works well.';

/** First-time setup, signing in, or replacing a temporary password. */
export function SignInPanel({ onDone }: { onDone?: () => void }) {
  const { session, setSession } = useSession();
  const [form, setForm] = useState({ username: '', password: '', current: '', repeat: '', workspace: '' });
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const mode = session?.setupNeeded ? 'setup' : session?.account ? 'password' : 'signIn';
  const choosing = mode !== 'signIn';
  const set = (key: keyof typeof form) => ({
    value: form[key],
    required: true,
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value }),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (choosing && form.password !== form.repeat) {
      setProblem('The two passwords are different.');
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      const { username, password, current, workspace } = form;
      setSession(
        mode === 'setup'
          ? await api<Session>('/session/setup', { method: 'POST', json: { username, password, workspace } })
          : mode === 'signIn'
          ? await api<Session>('/session', { method: 'POST', json: { username, password } })
          : await api<Session>('/session/password', { method: 'POST', json: { current, new: password } })
      );
      onDone?.();
    } catch (error) {
      setProblem(message(error));
    }
    setBusy(false);
  };

  return (
    <form onSubmit={submit} className={`${CARD} max-w-md mx-auto space-y-5`}>
      <div>
        <h2 className="text-xl font-semibold text-slate-900">
          {{ setup: 'Set up this app', signIn: 'Sign in', password: 'Choose your own password' }[mode]}
        </h2>
        {mode === 'setup' && (
          <p className="text-sm text-slate-600 mt-1">
            You will be the administrator. You can then add other people and decide what each of them sees.
          </p>
        )}
      </div>
      {mode !== 'password' && <Field label="Username" autoComplete="username" autoFocus {...set('username')} />}
      {mode === 'password' && (
        <Field label="Current password" type="password" autoComplete="current-password" autoFocus {...set('current')} />
      )}
      <Field
        label={mode === 'password' ? 'New password' : 'Password'}
        type="password"
        autoComplete={choosing ? 'new-password' : 'current-password'}
        hint={choosing ? PASSWORD_HINT : undefined}
        {...set('password')}
      />
      {choosing && <Field label="Repeat the password" type="password" autoComplete="new-password" {...set('repeat')} />}
      {mode === 'setup' && (
        <Field
          label="Name your first workspace"
          hint="A workspace holds one group's strategy and goals, for example Finance 2027."
          {...set('workspace')}
        />
      )}
      {problem && <Problem>{problem}</Problem>}
      <div className="flex gap-3">
        <Button type="submit" disabled={busy} className="flex-1">
          {busy ? 'One moment...' : { setup: 'Create the account', signIn: 'Sign in', password: 'Save password' }[mode]}
        </Button>
        {onDone && <Button kind="secondary" onClick={onDone}>Cancel</Button>}
      </div>
      {mode === 'signIn' && <p className="text-sm text-slate-600">Forgotten your password? Ask your administrator for a new one.</p>}
    </form>
  );
}
