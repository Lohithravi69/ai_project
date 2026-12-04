'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';

import { clearTokens, getAccessToken, getApiKey, getRefreshToken, getStoredUser, isAuthenticated } from '../lib/auth';
import { fetchMe } from '../lib/api';
import { Button } from './ui/button';

const AUTH_PAGES = new Set(['/login', '/register']);

export function AuthGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [authed, setAuthed] = useState(false);
  const [checking, setChecking] = useState(true);

  async function checkAuth() {
    const apiKeyOnly = !getAccessToken() && !getRefreshToken() && Boolean(getApiKey());
    if (apiKeyOnly) {
      setAuthed(true);
      setChecking(false);
      return;
    }
    if (!isAuthenticated()) {
      setAuthed(false);
      setChecking(false);
      return;
    }
    try {
      await fetchMe();
      setAuthed(true);
    } catch {
      clearTokens();
      setAuthed(false);
    } finally {
      setChecking(false);
    }
  }

  useEffect(() => {
    void checkAuth();

    function handleAuthChange() {
      void checkAuth();
    }
    window.addEventListener('aidev_auth_changed', handleAuthChange);
    window.addEventListener('storage', handleAuthChange);
    return () => {
      window.removeEventListener('aidev_auth_changed', handleAuthChange);
      window.removeEventListener('storage', handleAuthChange);
    };
  }, [pathname]);

  useEffect(() => {
    if (checking) return;
    const onAuthPage = pathname ? AUTH_PAGES.has(pathname) : false;
    if (!authed && !onAuthPage) {
      router.replace('/login');
    } else if (authed && onAuthPage) {
      router.replace('/');
    }
  }, [authed, checking, pathname, router]);

  if (checking) {
    return <div className="py-24 text-center text-sm text-white/50">Checking session…</div>;
  }

  return <>{children}</>;
}

export function LogoutButton() {
  const [mounted, setMounted] = useState(false);
  const [user, setUser] = useState<{ username: string; role: string } | null>(null);

  useEffect(() => {
    setMounted(true);
    setUser(getStoredUser());

    function onAuthChange() {
      setUser(getStoredUser());
    }
    window.addEventListener('aidev_auth_changed', onAuthChange);
    return () => {
      window.removeEventListener('aidev_auth_changed', onAuthChange);
    };
  }, []);

  if (!mounted || !user) return null;

  return (
    <div className="ml-auto flex items-center gap-3">
      <span className="text-xs text-white/40">
        {user.username} · {user.role}
      </span>
      <Button
        variant="outline"
        size="sm"
        onClick={() => {
          clearTokens();
          window.location.assign('/login');
        }}
      >
        Logout
      </Button>
    </div>
  );
}
