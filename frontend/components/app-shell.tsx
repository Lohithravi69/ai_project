'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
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
  Search,
  Terminal,
  PanelLeftClose,
  PanelLeftOpen,
  type LucideIcon,
} from 'lucide-react';
import { LogoutButton } from './auth-gate';
import { NeuralBackground3D } from './3d/neural-background-3d';
import { CommandPalette } from './command-palette';
import { useWorkspace } from '../lib/workspace-context';

interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  badge?: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const NAV_SECTIONS: NavSection[] = [
  {
    title: 'Command Center',
    items: [
      { label: 'Mission Control', href: '/', icon: LayoutDashboard },
      { label: 'Agent Timeline', href: '/agent-timeline', icon: Clock },
    ],
  },
  {
    title: 'Code Intelligence',
    items: [
      { label: 'RAG Copilot', href: '/rag-chat', icon: MessageSquareCode },
      { label: 'Semantic Search', href: '/semantic-search', icon: FileSearch },
      { label: '3D Project Graph', href: '/project-graph', icon: Network },
      { label: 'Memory Context', href: '/memory-viewer', icon: Brain },
    ],
  },
  {
    title: 'Autonomous Engineering',
    items: [
      { label: 'Execution Planner', href: '/execution-planner', icon: Zap },
      { label: 'Autonomous Tasks', href: '/autonomous', icon: Bot },
      { label: 'Approval Center', href: '/approval-center', icon: ShieldCheck, badge: 'Gate' },
    ],
  },
  {
    title: 'Health & Security',
    items: [
      { label: 'Project Health', href: '/project-health', icon: Activity },
      { label: 'Technical Debt', href: '/technical-debt', icon: FileCode2 },
      { label: 'Security Advisor', href: '/security-advisor', icon: ShieldAlert },
      { label: 'System Diagnostics', href: '/system-health', icon: Cpu },
      { label: 'Biometric Passkeys', href: '/passkeys', icon: Fingerprint },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const {
    setCommandPaletteOpen,
  } = useWorkspace();

  const activeItem = NAV_SECTIONS.flatMap((s) => s.items).find((i) => i.href === pathname);
  const PageIcon = activeItem?.icon ?? Terminal;
  const pageTitle = activeItem ? activeItem.label : 'AI Dev OS';

  const isAuthPage = pathname === '/login' || pathname === '/register';
  if (isAuthPage) {
    return (
      <div className="relative min-h-screen bg-[#050811] text-slate-100 flex flex-col items-center justify-center p-4 overflow-hidden">
        <NeuralBackground3D />
        <div className="relative z-10 w-full flex items-center justify-center">{children}</div>
      </div>
    );
  }

  return (
    <div className="relative flex min-h-screen bg-[#050811] text-slate-100 overflow-x-hidden">
      {/* 3D Dynamic Neural Background Mesh */}
      <NeuralBackground3D />

      {/* Global Command Palette */}
      <CommandPalette />

      {/* Mobile Sidebar Overlay Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Collapsible Left-Hand Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-white/10 bg-[#080d1a]/95 backdrop-blur-2xl transition-all duration-300 ease-in-out lg:static ${
          isSidebarCollapsed ? 'lg:w-16 w-64' : 'w-64'
        } ${sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-white/10 px-3.5">
          <Link href="/" className="flex items-center gap-2.5 group min-w-0">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-blue-500/40 bg-gradient-to-br from-blue-500/20 to-indigo-600/20 shadow-lg shadow-blue-500/10 group-hover:border-blue-400 transition-colors shrink-0">
              <Zap size={18} className="text-blue-400" />
            </div>
            {!isSidebarCollapsed && (
              <div className="truncate">
                <div className="text-sm font-bold tracking-tight text-white group-hover:text-blue-300 transition-colors">
                  AI DEV OS
                </div>
                <div className="text-[10px] font-medium tracking-widest text-white/40 uppercase font-mono">
                  Workstation
                </div>
              </div>
            )}
          </Link>

          {/* Desktop Collapse / Expand Toggle */}
          <button
            type="button"
            className="hidden lg:flex items-center justify-center rounded-lg p-1.5 text-white/40 hover:bg-white/10 hover:text-white transition cursor-pointer"
            onClick={() => setIsSidebarCollapsed((prev) => !prev)}
            title={isSidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {isSidebarCollapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>

          {/* Close button on mobile */}
          <button
            type="button"
            className="rounded-lg p-1.5 text-white/50 hover:bg-white/10 hover:text-white lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            ✕
          </button>
        </div>

        {/* Scrollable Navigation Sections */}
        <div className="flex-1 overflow-y-auto px-2 py-4 space-y-6">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title} className="space-y-1">
              {!isSidebarCollapsed && (
                <div className="px-3 text-[10px] font-semibold uppercase tracking-wider text-white/40 truncate">
                  {section.title}
                </div>
              )}
              <div className="space-y-0.5 pt-1">
                {section.items.map((item) => {
                  const isActive = pathname === item.href;
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setSidebarOpen(false)}
                      title={isSidebarCollapsed ? item.label : undefined}
                      className={`group relative flex items-center ${
                        isSidebarCollapsed ? 'justify-center px-2' : 'justify-between px-3'
                      } rounded-xl py-2 text-xs font-medium transition-all ${
                        isActive
                          ? 'bg-blue-600/20 text-blue-300 font-semibold shadow-[inset_0_0_12px_rgba(59,130,246,0.15)] border border-blue-500/30'
                          : 'text-white/70 hover:bg-white/[0.05] hover:text-white border border-transparent'
                      }`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <Icon
                          size={16}
                          className={`${
                            isActive ? 'text-blue-400' : 'text-white/50 group-hover:text-white/80'
                          } transition-colors shrink-0`}
                        />
                        {!isSidebarCollapsed && <span className="truncate">{item.label}</span>}
                      </div>
                      {!isSidebarCollapsed && item.badge && (
                        <span className="rounded-md bg-amber-500/20 px-1.5 py-0.5 text-[9px] font-semibold text-amber-300 border border-amber-500/30">
                          {item.badge}
                        </span>
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        {/* User / Workstation Footer */}
        <div className="border-t border-white/10 p-2.5 bg-black/30">
          <div className="flex items-center justify-between rounded-xl border border-white/5 bg-white/[0.02] p-2">
            <div className="flex items-center gap-2 min-w-0">
              <div className="relative flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600/20 text-xs font-bold text-blue-300 border border-blue-500/30 font-mono shrink-0">
                L
                <span className="absolute -bottom-0.5 -right-0.5 h-2 w-2 rounded-full bg-emerald-500 border border-[#080d1a]" />
              </div>
              {!isSidebarCollapsed && (
                <div className="min-w-0 truncate">
                  <div className="text-xs font-medium text-white leading-tight truncate">Lohith</div>
                  <div className="text-[10px] text-white/40 font-mono truncate">Owner</div>
                </div>
              )}
            </div>
            {!isSidebarCollapsed && <LogoutButton />}
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Top Header Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-white/10 bg-[#080d1a]/80 px-6 backdrop-blur-xl gap-4">
          <div className="flex items-center gap-3">
            {/* Sidebar Toggle Button for Mobile */}
            <button
              type="button"
              className="rounded-xl border border-white/10 bg-white/5 p-2 text-white/70 hover:bg-white/10 hover:text-white lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              ☰
            </button>

            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <PageIcon size={16} className="text-blue-400" />
              <span>{pageTitle}</span>
            </div>
          </div>

          {/* Right Global Search & Passkey */}
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setCommandPaletteOpen(true)}
              className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-white/60 transition hover:border-blue-500/40 hover:bg-white/10 hover:text-white cursor-pointer"
            >
              <Search size={13} className="text-blue-400" />
              <span>Type / or Ctrl+K to search</span>
              <kbd className="rounded border border-white/15 bg-black/40 px-1.5 py-0.5 text-[10px] text-white/40 font-mono">
                Ctrl K
              </kbd>
            </button>

            <Link
              href="/passkeys"
              className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-white/80 transition hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300"
            >
              <Fingerprint size={14} className="text-cyan-400" />
              <span className="hidden lg:inline">Passkeys</span>
            </Link>
          </div>
        </header>

        {/* Page Content Body */}
        <main className="flex-1 overflow-y-auto p-6 md:p-8">
          <div className="mx-auto max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
