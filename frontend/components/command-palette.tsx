'use client';

import { useEffect, useState, useMemo } from 'react';
import { useRouter } from 'next/navigation';
import {
  LayoutDashboard,
  Clock,
  MessageSquareCode,
  FileSearch,
  Network,
  Brain,
  Zap,
  Bot,
  ShieldCheck,
  Activity,
  FileCode2,
  ShieldAlert,
  Cpu,
  Fingerprint,
  RefreshCw,
  Lock,
  FolderGit2,
  Search,
  CornerDownLeft,
  type LucideIcon,
} from 'lucide-react';
import { useWorkspace } from '../lib/workspace-context';

interface CommandItem {
  id: string;
  title: string;
  category: 'Pages' | 'Repositories' | 'Actions';
  icon: LucideIcon;
  iconColor?: string;
  action: () => void;
  badge?: string;
}

export function CommandPalette() {
  const router = useRouter();
  const {
    commandPaletteOpen,
    setCommandPaletteOpen,
    repositories,
    setActiveRepositoryId,
    scanAllRepositories,
    refreshRepositories,
  } = useWorkspace();

  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);

  const items: CommandItem[] = useMemo(() => {
    const list: CommandItem[] = [
      // Quick Actions
      {
        id: 'action-scan-all',
        title: 'Scan All Unindexed Repositories',
        category: 'Actions',
        icon: Zap,
        iconColor: 'text-amber-400',
        action: () => {
          void scanAllRepositories();
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'action-refresh',
        title: 'Refresh Workspace Repositories',
        category: 'Actions',
        icon: RefreshCw,
        iconColor: 'text-blue-400',
        action: () => {
          void refreshRepositories();
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'action-lock',
        title: 'Lock Workstation (Biometric Security)',
        category: 'Actions',
        icon: Lock,
        iconColor: 'text-red-400',
        action: () => {
          window.location.assign('/login');
        },
      },

      // Navigation Pages
      {
        id: 'nav-dashboard',
        title: 'Mission Control Dashboard',
        category: 'Pages',
        icon: LayoutDashboard,
        iconColor: 'text-blue-400',
        action: () => {
          router.push('/');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-rag-chat',
        title: 'RAG Architecture Copilot',
        category: 'Pages',
        icon: MessageSquareCode,
        iconColor: 'text-blue-400',
        action: () => {
          router.push('/rag-chat');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-semantic-search',
        title: 'Semantic Vector Search',
        category: 'Pages',
        icon: FileSearch,
        iconColor: 'text-indigo-400',
        action: () => {
          router.push('/semantic-search');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-project-graph',
        title: '3D Project Graph Topology',
        category: 'Pages',
        icon: Network,
        iconColor: 'text-cyan-400',
        action: () => {
          router.push('/project-graph');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-execution-planner',
        title: 'Autonomous Execution Planner',
        category: 'Pages',
        icon: Zap,
        iconColor: 'text-purple-400',
        action: () => {
          router.push('/execution-planner');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-autonomous',
        title: 'Autonomous Tasks & Agents',
        category: 'Pages',
        icon: Bot,
        iconColor: 'text-purple-400',
        action: () => {
          router.push('/autonomous');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-approval-center',
        title: 'Human-in-the-Loop Approval Center',
        category: 'Pages',
        icon: ShieldCheck,
        iconColor: 'text-amber-400',
        action: () => {
          router.push('/approval-center');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-project-health',
        title: 'Project Code Health & Quality',
        category: 'Pages',
        icon: Activity,
        iconColor: 'text-emerald-400',
        action: () => {
          router.push('/project-health');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-security-advisor',
        title: 'Security & Vulnerability Advisor',
        category: 'Pages',
        icon: ShieldAlert,
        iconColor: 'text-red-400',
        action: () => {
          router.push('/security-advisor');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-passkeys',
        title: 'Windows Hello Biometric Passkeys',
        category: 'Pages',
        icon: Fingerprint,
        iconColor: 'text-cyan-400',
        action: () => {
          router.push('/passkeys');
          setCommandPaletteOpen(false);
        },
      },
      {
        id: 'nav-system-health',
        title: 'System Health & Engine Diagnostics',
        category: 'Pages',
        icon: Cpu,
        iconColor: 'text-emerald-400',
        action: () => {
          router.push('/system-health');
          setCommandPaletteOpen(false);
        },
      },
    ];

    // Add Repositories
    repositories.forEach((repo) => {
      list.push({
        id: `repo-${repo.id}`,
        title: repo.full_name,
        category: 'Repositories',
        icon: FolderGit2,
        iconColor: 'text-indigo-400',
        badge: repo.scan_status,
        action: () => {
          setActiveRepositoryId(repo.id);
          router.push('/');
          setCommandPaletteOpen(false);
        },
      });
    });

    return list;
  }, [repositories, router, scanAllRepositories, refreshRepositories, setActiveRepositoryId, setCommandPaletteOpen]);

  const filteredItems = useMemo(() => {
    if (!query.trim()) return items;
    const q = query.toLowerCase();
    return items.filter(
      (item) => item.title.toLowerCase().includes(q) || item.category.toLowerCase().includes(q),
    );
  }, [items, query]);

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  // Keyboard navigation
  useEffect(() => {
    if (!commandPaletteOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIndex((prev) => (prev + 1) % Math.max(1, filteredItems.length));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIndex((prev) => (prev - 1 + filteredItems.length) % Math.max(1, filteredItems.length));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (filteredItems[selectedIndex]) {
          filteredItems[selectedIndex].action();
        }
      } else if (e.key === 'Escape') {
        e.preventDefault();
        setCommandPaletteOpen(false);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [commandPaletteOpen, filteredItems, selectedIndex, setCommandPaletteOpen]);

  if (!commandPaletteOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4 bg-black/70 backdrop-blur-md animate-fadeIn">
      {/* Backdrop click to close */}
      <div className="fixed inset-0" onClick={() => setCommandPaletteOpen(false)} />

      {/* Palette Container */}
      <div className="relative z-10 w-full max-w-xl rounded-2xl border border-white/15 bg-[#0a0f1d]/95 p-3 shadow-2xl backdrop-blur-2xl">
        {/* Search Header */}
        <div className="flex items-center gap-3 border-b border-white/10 px-3 pb-3">
          <Search size={18} className="text-blue-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a command, repository, or tool (Ctrl+K)..."
            className="flex-1 bg-transparent text-sm text-white placeholder:text-white/40 focus:outline-none"
            autoFocus
          />
          <span className="rounded-lg border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-white/50 font-mono">
            ESC
          </span>
        </div>

        {/* Results List */}
        <div className="mt-2 max-h-80 space-y-1 overflow-y-auto pr-1">
          {filteredItems.length === 0 ? (
            <div className="py-8 text-center text-xs text-white/40">No matching commands found</div>
          ) : (
            filteredItems.map((item, idx) => {
              const isSelected = idx === selectedIndex;
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  onClick={item.action}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-xs transition cursor-pointer ${
                    isSelected
                      ? 'bg-blue-600/20 text-white border border-blue-500/40 shadow-sm'
                      : 'text-white/70 hover:bg-white/5 hover:text-white border border-transparent'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/[0.03]">
                      <Icon size={14} className={item.iconColor || 'text-white/70'} />
                    </div>
                    <div>
                      <div className="font-semibold text-white">{item.title}</div>
                      <div className="text-[10px] text-white/40">{item.category}</div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {item.badge && (
                      <span className="rounded-md border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-white/60 font-mono">
                        {item.badge}
                      </span>
                    )}
                    {isSelected && <CornerDownLeft size={12} className="text-blue-400" />}
                  </div>
                </button>
              );
            })
          )}
        </div>

        {/* Footer info */}
        <div className="mt-2 flex items-center justify-between border-t border-white/10 px-3 pt-2 text-[10px] text-white/40 font-mono">
          <span>↑ ↓ navigate · ↵ execute</span>
          <span>AI DEV OS ENGINE</span>
        </div>
      </div>
    </div>
  );
}
