import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from 'react';
import { api, message, nameWorkspace, whenSignedOut } from '../lib/api';

export interface Account {
  username: string;
  admin: boolean;
  mustChangePassword: boolean;
}

export interface WorkspaceAccess {
  id: string;
  name: string;
  role: 'editor' | 'manager';
  /** The manager's name or code in the goals file. Empty for editors. */
  manager: string;
}

export interface Session {
  /** One person on their own computer: no passwords and no other people */
  laptop: boolean;
  /** True until the first account has been created */
  setupNeeded: boolean;
  account: Account | null;
  workspaces: WorkspaceAccess[];
}

interface SessionContextType {
  session: Session | null;
  problem: string | null;
  workspace: WorkspaceAccess | null;
  setSession: (session: Session) => void;
  openWorkspace: (id: string) => void;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<SessionContextType | undefined>(undefined);
const REMEMBERED = 'sgaa_workspace';

function remembered(): string | null {
  try {
    return localStorage.getItem(REMEMBERED);
  } catch {
    return null;
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [chosen, setChosen] = useState<string | null>(remembered);
  const [problem, setProblem] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setSession(await api<Session>('/session'));
      setProblem(null);
    } catch (error) {
      setProblem(message(error));
    }
  }, []);

  useEffect(() => {
    whenSignedOut(refresh);
    refresh();
  }, [refresh]);

  const workspace = session?.workspaces.find((w) => w.id === chosen) ?? session?.workspaces[0] ?? null;
  // Set while rendering, so the first call a screen makes already names the workspace
  nameWorkspace(workspace?.id ?? null);

  const openWorkspace = (id: string) => {
    try {
      localStorage.setItem(REMEMBERED, id);
    } catch {
      // storage is blocked, so the choice lasts until the page is closed
    }
    setChosen(id);
  };

  const signOut = async () => {
    await api('/session', { method: 'DELETE' }).catch(() => undefined);
    await refresh();
  };

  return (
    <SessionContext.Provider value={{ session, problem, workspace, setSession, openWorkspace, refresh, signOut }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error('useSession must be used within a SessionProvider');
  return context;
}
