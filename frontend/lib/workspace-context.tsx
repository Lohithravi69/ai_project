'use client';

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { fetchRepositories, queueScan, syncGitHubRepositories } from './api';
import type { Repository } from './types';

interface WorkspaceContextType {
  repositories: Repository[];
  activeRepository: Repository | null;
  activeRepositoryId: string;
  setActiveRepositoryId: (id: string) => void;
  refreshRepositories: () => Promise<void>;
  githubToken: string;
  setGithubToken: (token: string) => void;
  accountName: string;
  setAccountName: (name: string) => void;
  isScanningAll: boolean;
  scanAllRepositories: () => Promise<void>;
  commandPaletteOpen: boolean;
  setCommandPaletteOpen: (open: boolean) => void;
}

const WorkspaceContext = createContext<WorkspaceContextType | null>(null);

const STORAGE_KEY_REPO = 'aidev_active_repo_id';
const STORAGE_KEY_TOKEN = 'aidev_github_token';
const STORAGE_KEY_ACCOUNT = 'aidev_github_account';

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [activeRepositoryId, setActiveRepositoryIdState] = useState<string>('');
  const [githubToken, setGithubTokenState] = useState<string>('');
  const [accountName, setAccountNameState] = useState<string>('Lohithravi69');
  const [isScanningAll, setIsScanningAll] = useState(false);
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);

  // Load persisted state from localStorage
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const savedRepo = localStorage.getItem(STORAGE_KEY_REPO);
    if (savedRepo) setActiveRepositoryIdState(savedRepo);

    const savedToken = localStorage.getItem(STORAGE_KEY_TOKEN);
    if (savedToken) setGithubTokenState(savedToken);

    const savedAccount = localStorage.getItem(STORAGE_KEY_ACCOUNT);
    if (savedAccount) setAccountNameState(savedAccount);
  }, []);

  const setGithubToken = (token: string) => {
    setGithubTokenState(token);
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_TOKEN, token);
    }
  };

  const setAccountName = (name: string) => {
    setAccountNameState(name);
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_ACCOUNT, name);
    }
  };

  const setActiveRepositoryId = (id: string) => {
    setActiveRepositoryIdState(id);
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_REPO, id);
    }
  };

  const refreshRepositories = useCallback(async () => {
    try {
      const data = await fetchRepositories();
      setRepositories(data);
      if (data.length > 0 && (!activeRepositoryId || !data.some((r) => r.id === activeRepositoryId))) {
        setActiveRepositoryId(data[0].id);
      }
    } catch {
      // Ignored if unauthenticated
    }
  }, [activeRepositoryId]);

  useEffect(() => {
    void refreshRepositories();
  }, [refreshRepositories]);

  // Global Keyboard Shortcut for Ctrl+K / Cmd+K
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const scanAllRepositories = async () => {
    if (isScanningAll || repositories.length === 0) return;
    setIsScanningAll(true);
    try {
      for (const repo of repositories) {
        if (repo.scan_status !== 'completed' && repo.scan_status !== 'ready') {
          await queueScan(repo.id, githubToken || undefined).catch(() => null);
        }
      }
      await refreshRepositories();
    } finally {
      setIsScanningAll(false);
    }
  };

  const activeRepository = repositories.find((r) => r.id === activeRepositoryId) ?? repositories[0] ?? null;

  return (
    <WorkspaceContext.Provider
      value={{
        repositories,
        activeRepository,
        activeRepositoryId,
        setActiveRepositoryId,
        refreshRepositories,
        githubToken,
        setGithubToken,
        accountName,
        setAccountName,
        isScanningAll,
        scanAllRepositories,
        commandPaletteOpen,
        setCommandPaletteOpen,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error('useWorkspace must be used within a WorkspaceProvider');
  }
  return context;
}
