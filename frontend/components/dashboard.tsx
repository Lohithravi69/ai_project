'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import {
  FolderGit2,
  FileCode,
  Zap,
  ShieldCheck,
  MessageSquareCode,
  FileSearch,
  Network,
  Activity,
  ShieldAlert,
  ArrowUpRight,
  RefreshCw,
  Settings,
  AlertTriangle,
  GitBranch,
  Sparkles,
  Search,
  Plus,
  Send,
  Code2,
  Radio,
  ArrowLeft,
  Terminal,
  Cpu,
  Layers,
  Bot,
  User as UserIcon,
  Trash2,
  CornerDownLeft,
  Copy,
  Check,
  ExternalLink,
  Key,
  Sliders,
  CheckCircle2,
  Play,
  FileCheck,
} from 'lucide-react';
import {
  connectGitHub,
  fetchRepositorySummary,
  queueScan,
  syncGitHubRepositories,
  testGitHubToken,
  v4ListApprovalRequests,
  sendChat,
  applyFileFix,
  fetchAISettings,
  updateAISettings,
  type AISettings,
} from '../lib/api';
import type { ProjectSummary, Repository } from '../lib/types';
import { subscribeTaskEvents } from '../lib/stream';
import { useWorkspace } from '../lib/workspace-context';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Input } from './ui/input';
import { HologramIcon } from './ui/hologram-icon';
import { VSCodeEditor } from './vscode-editor';
import { RepositoryOverview } from './repository-overview';

type Message = {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  timestamp: string;
  repoContext?: string | null;
  targetFile?: string | null;
  proposedCode?: string | null;
};

const DONE_SCAN_STATES = ['scanned', 'synced', 'completed', 'ready'];

function scanBadgeVariant(status: string): 'default' | 'secondary' | 'destructive' | 'outline' | 'warning' {
  if (DONE_SCAN_STATES.includes(status)) return 'default';
  if (status === 'queued' || status === 'scanning') return 'secondary';
  if (status === 'failed') return 'destructive';
  return 'outline';
}

function extractCodeAndFile(markdownText: string): { filePath: string | null; code: string | null } {
  let filePath: string | null = null;
  let code: string | null = null;

  // Extract filename e.g. `path/to/file.ext`
  const fileMatch = markdownText.match(/`([a-zA-Z0-9_\-./\\]+\.[a-zA-Z0-9]+)`/);
  if (fileMatch) {
    filePath = fileMatch[1];
  }

  // Extract code block
  const codeMatch = markdownText.match(/```[a-zA-Z0-9_-]*\n([\s\S]*?)```/);
  if (codeMatch) {
    code = codeMatch[1];
  }

  return { filePath, code };
}

export function Dashboard() {
  const {
    repositories,
    activeRepositoryId,
    setActiveRepositoryId,
    refreshRepositories,
    githubToken,
    setGithubToken,
    accountName,
    setAccountName,
  } = useWorkspace();

  // Navigation State: 'chat' | 'repo-overview' | 'vscode'
  const [viewState, setViewState] = useState<'chat' | 'repo-overview' | 'vscode'>('chat');
  const [selectedRepo, setSelectedRepo] = useState<Repository | null>(null);
  const [summary, setSummary] = useState<ProjectSummary | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<Array<Record<string, any>>>([]);
  const [repoSearch, setRepoSearch] = useState('');
  const [appliedMsgIds, setAppliedMsgIds] = useState<Set<string>>(new Set());
  const [applyingId, setApplyingId] = useState<string | null>(null);

  // AI Engine State
  const [aiSettings, setAiSettings] = useState<AISettings>({
    has_gemini: false,
    has_openai: false,
    has_groq: false,
    ollama_base_url: 'http://localhost:11434',
    ai_provider: 'auto',
    active_engine: 'Ollama qwen2.5-coder:1.5b (Local)',
  });

  // Chatbot State & Multi-turn History
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome-1',
      sender: 'assistant',
      text:
        '### ⚡ AGY Autonomous Agent Workflow & Pair Programmer\n\n' +
        'I am your **Autonomous AI Coding Agent**. I inspect live disk files, AST syntax trees, compute complexities, and propose direct code changes.\n\n' +
        '- **🌐 Global Workspace**: Ask me general coding questions, system architecture, or multi-project queries.\n' +
        '- **📦 Scoped Repository**: Select any repository on the left to lock context, propose refactoring, and **1-click apply changes** directly to disk.\n\n' +
        'How can I help you build or improve your code today?',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [inputPrompt, setInputPrompt] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('Ready');

  const currentRepo = useMemo(() => {
    return selectedRepo || repositories.find((r) => r.id === activeRepositoryId) || null;
  }, [selectedRepo, repositories, activeRepositoryId]);

  const loadRepositoryData = useCallback(async (repositoryId: string) => {
    const summaryData = await fetchRepositorySummary(repositoryId).catch(() => null);
    if (summaryData) setSummary(summaryData);
  }, []);

  const loadApprovals = useCallback(async () => {
    try {
      const data = await v4ListApprovalRequests();
      setPendingApprovals(data || []);
    } catch {
      // Ignore
    }
  }, []);

  const loadSettings = useCallback(async () => {
    try {
      const s = await fetchAISettings();
      setAiSettings(s);
    } catch {
      // Ignore
    }
  }, []);

  useEffect(() => {
    void loadApprovals();
    void loadSettings();
  }, [loadApprovals, loadSettings]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  useEffect(() => {
    const unsubscribe = subscribeTaskEvents((event) => {
      if (!event.repository_id) return;
      void refreshRepositories();
      if (event.event === 'completed' || event.event === 'failed') {
        if (event.repository_id === activeRepositoryId) void loadRepositoryData(event.repository_id);
        setStatus(event.event === 'completed' ? 'Scan completed' : 'Scan failed');
      } else if (event.event === 'started') {
        setStatus('Scanning repository…');
      }
    });
    return unsubscribe;
  }, [activeRepositoryId, loadRepositoryData, refreshRepositories]);

  // When a user selects a repository from the left sidebar -> Navigate to Repository Overview Page
  function handleSelectRepository(repo: Repository) {
    setSelectedRepo(repo);
    setActiveRepositoryId(repo.id);
    setViewState('repo-overview');
  }

  function handleSwitchToGlobal() {
    setSelectedRepo(null);
    const globalMsg: Message = {
      id: `global-${Date.now()}`,
      sender: 'assistant',
      text:
        `### 🌐 Switched to Global Workspace Mode\n\n` +
        `I am now listening across all **${repositories.length} Connected Repositories**. You can ask global questions, search across all codebases, or run cross-project security audits.`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    setMessages((prev) => [...prev, globalMsg]);
  }

  async function handleSendMessage(promptToSend?: string) {
    const text = (promptToSend || inputPrompt).trim();
    if (!text || isTyping) return;

    const userMessage: Message = {
      id: `user-${Date.now()}`,
      sender: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      repoContext: selectedRepo?.full_name || null,
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputPrompt('');
    setIsTyping(true);

    try {
      const targetRepoId = selectedRepo ? selectedRepo.id : '';
      const res = await sendChat(targetRepoId, text);

      const { filePath, code } = extractCodeAndFile(res.answer);

      const aiMessage: Message = {
        id: `ai-${Date.now()}`,
        sender: 'assistant',
        text: res.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        repoContext: selectedRepo?.full_name || null,
        targetFile: filePath,
        proposedCode: code,
      };
      setMessages((prev) => [...prev, aiMessage]);
    } catch (err: any) {
      const errorMsg: Message = {
        id: `err-${Date.now()}`,
        sender: 'assistant',
        text: `⚠️ **Error communicating with AI Engine**: ${err?.message || String(err)}`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsTyping(false);
    }
  }

  async function handleApplyCodeFix(msgId: string, filePath: string, code: string) {
    if (!selectedRepo || applyingId) return;
    setApplyingId(msgId);
    try {
      await applyFileFix(selectedRepo.id, filePath, code);
      setAppliedMsgIds((prev) => new Set([...prev, msgId]));
      void loadRepositoryData(selectedRepo.id);
    } catch (e: any) {
      alert(`Failed to apply changes: ${e?.message || e}`);
    } finally {
      setApplyingId(null);
    }
  }

  function handleCopyText(id: string, text: string) {
    void navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  }

  function handleClearChat() {
    setMessages([
      {
        id: `reset-${Date.now()}`,
        sender: 'assistant',
        text:
          selectedRepo
            ? `### 🤖 Conversation Reset for \`${selectedRepo.full_name}\`\n\nReady for your questions and code enhancements.`
            : `### 🤖 Conversation Reset (Global Mode)\n\nReady to assist across all repositories and tools.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      },
    ]);
  }

  const filteredRepos = useMemo(() => {
    if (!repoSearch.trim()) return repositories;
    const q = repoSearch.toLowerCase();
    return repositories.filter((r) => r.full_name.toLowerCase().includes(q) || r.local_path.toLowerCase().includes(q));
  }, [repositories, repoSearch]);

  // ── VIEW STATE: FULL VS CODE STUDIO PLAYGROUND ──
  if (viewState === 'vscode' && selectedRepo) {
    return (
      <VSCodeEditor
        repositoryId={selectedRepo.id}
        repositoryName={selectedRepo.full_name}
        onBackToDashboard={() => setViewState('repo-overview')}
        onFileSaved={() => void loadRepositoryData(selectedRepo.id)}
      />
    );
  }

  // ── VIEW STATE: DEDICATED REPOSITORY OVERVIEW & README PAGE ──
  if (viewState === 'repo-overview' && selectedRepo) {
    return (
      <RepositoryOverview
        repository={selectedRepo}
        onBack={() => {
          setSelectedRepo(null);
          setViewState('chat');
        }}
        onOpenVSCode={() => setViewState('vscode')}
      />
    );
  }

  // ── VIEW STATE: CONVERSATIONAL CHATBOT & DASHBOARD ──
  return (
    <div className="space-y-4 animate-fadeIn">
      {/* ── Pending Approvals Banner (If any) ── */}
      {pendingApprovals.length > 0 && (
        <div className="flex items-center justify-between rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3.5 shadow-lg">
          <div className="flex items-center gap-3">
            <HologramIcon icon={AlertTriangle} variant="amber" size="md" />
            <div>
              <p className="font-bold text-xs sm:text-sm text-white">
                {pendingApprovals.length} Autonomous Operation{pendingApprovals.length > 1 ? 's' : ''} Awaiting Human Approval
              </p>
              <p className="text-[11px] text-white/60">Review code diffs and grant execution permission.</p>
            </div>
          </div>
          <Link
            href="/approval-center"
            className="flex items-center gap-1.5 rounded-xl bg-amber-500 px-3.5 py-1.5 text-xs font-bold text-black hover:bg-amber-400 transition shadow-md"
          >
            <span>Review Approvals</span>
            <ArrowUpRight size={14} />
          </Link>
        </div>
      )}

      {/* ── Main Dashboard Layout: Left Repositories Sidebar + Center Conversational AI Chatbot ── */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr] h-[calc(100vh-8.5rem)] min-h-[640px]">
        
        {/* ── Left Column: Top Repositories List ── */}
        <Card className="border-white/10 bg-[#0c1324]/85 shadow-xl flex flex-col h-full overflow-hidden">
          <CardHeader className="p-3.5 pb-2 border-b border-white/5 shrink-0">
            <div className="flex items-center justify-between w-full">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-white flex items-center gap-1.5">
                <FolderGit2 size={13} className="text-blue-400" />
                <span>Repositories</span>
              </CardTitle>
              <Badge variant="outline" className="text-[9px] px-1.5 py-0 border-emerald-500/40 text-emerald-400 bg-emerald-500/10">
                🟢 Ollama Ready
              </Badge>
            </div>

            {/* Find a repository search input */}
            <div className="relative flex items-center mt-2.5">
              <Search size={11} className="absolute left-2.5 text-white/40" />
              <input
                type="text"
                value={repoSearch}
                onChange={(e) => setRepoSearch(e.target.value)}
                placeholder="Find a repository..."
                className="w-full rounded-xl bg-black/40 py-1.5 pl-7 pr-2.5 text-xs text-white placeholder:text-white/30 border border-white/10 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </CardHeader>

          {/* Repositories Scrollable List */}
          <CardContent className="p-2 flex-1 overflow-y-auto space-y-1">
            {/* Global Workspace Mode Pill */}
            <button
              type="button"
              onClick={handleSwitchToGlobal}
              className={`group flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left text-xs transition cursor-pointer ${
                !selectedRepo
                  ? 'bg-blue-600/25 text-blue-300 font-bold border border-blue-500/50 shadow-sm'
                  : 'text-white/70 hover:bg-white/[0.04] hover:text-white border border-transparent'
              }`}
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="h-2 w-2 rounded-full bg-cyan-400 shrink-0 shadow-[0_0_8px_rgba(6,182,212,0.6)]" />
                <span className="truncate font-medium text-[11px]">🌐 Global Workspace</span>
              </div>
              <Badge variant="outline" className="text-[8px] font-mono border-white/10 text-white/50">
                {repositories.length} repos
              </Badge>
            </button>

            <div className="my-1 border-t border-white/5" />

            {/* List of Scoped Repositories */}
            {filteredRepos.map((repo) => {
              const isSelected = selectedRepo?.id === repo.id;
              const isPython = repo.full_name.toLowerCase().includes('py') || repo.full_name.includes('task');
              const isTS = repo.full_name.toLowerCase().includes('portfolio') || repo.full_name.includes('app');
              return (
                <button
                  key={repo.id}
                  type="button"
                  onClick={() => handleSelectRepository(repo)}
                  className={`group flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left text-xs transition cursor-pointer ${
                    isSelected
                      ? 'bg-blue-600/20 text-white font-semibold border border-blue-500/40 shadow-sm'
                      : 'text-white/70 hover:bg-white/[0.04] hover:text-white border border-transparent'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className={`h-2 w-2 rounded-full shrink-0 ${
                        isPython ? 'bg-yellow-400' : isTS ? 'bg-blue-400' : 'bg-purple-400'
                      }`}
                    />
                    <span className="truncate font-mono text-[11px] group-hover:text-blue-300 transition-colors">
                      {repo.full_name}
                    </span>
                  </div>
                  <Badge variant={scanBadgeVariant(repo.scan_status)} className="text-[8px] uppercase px-1 py-0 shrink-0 font-mono">
                    {repo.scan_status}
                  </Badge>
                </button>
              );
            })}
          </CardContent>

          {/* Account Footnote */}
          <div className="border-t border-white/5 p-2.5 bg-black/20 shrink-0 flex items-center justify-between text-[10px] text-white/40">
            <span className="font-mono">@{accountName || 'Lohithravi69'}</span>
            <button
              type="button"
              onClick={() => void refreshRepositories()}
              className="hover:text-blue-400 transition cursor-pointer"
              disabled={busy}
            >
              🔄 Refresh
            </button>
          </div>
        </Card>

        {/* ── Center Area: Full Conversational AI Chatbot & Pair Programmer ── */}
        <Card className="border-white/10 bg-[#0c1324]/90 shadow-2xl flex flex-col h-full overflow-hidden backdrop-blur-xl">
          
          {/* Chatbot Top Header & Scope Bar */}
          <div className="flex items-center justify-between border-b border-white/10 px-4 py-3 bg-[#080d1a]/80 shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30">
                <Bot size={16} />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="text-xs sm:text-sm font-bold text-white truncate font-sans">
                    AGY Autonomous Agent
                  </h2>
                  {selectedRepo ? (
                    <Badge variant="default" className="text-[9px] font-mono bg-blue-600/30 border-blue-500/40 text-blue-300">
                      📦 {selectedRepo.full_name}
                    </Badge>
                  ) : (
                    <Badge variant="secondary" className="text-[9px] font-mono bg-cyan-500/10 border-cyan-500/30 text-cyan-300">
                      🌐 Global Workspace
                    </Badge>
                  )}
                  <span className="flex items-center gap-1 rounded-md bg-emerald-500/10 border border-emerald-500/30 px-1.5 py-0.5 text-[9px] text-emerald-300 font-mono">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    <span>Ollama qwen2.5-coder:1.5b</span>
                  </span>
                </div>
                <p className="text-[10px] text-white/50 truncate">
                  {selectedRepo
                    ? `Scoped to ${selectedRepo.full_name} — Autonomous refactoring & 1-click code application`
                    : 'Monitoring all 13 repositories & engineering services'}
                </p>
              </div>
            </div>

            {/* Header Actions */}
            <div className="flex items-center gap-2 shrink-0">
              {selectedRepo && (
                <Button
                  size="sm"
                  onClick={() => setViewState('vscode')}
                  className="h-7 px-3 text-[11px] font-bold bg-blue-600 hover:bg-blue-500 text-white rounded-lg shadow-md shadow-blue-500/20 gap-1.5 cursor-pointer"
                >
                  <Code2 size={12} />
                  <span>Edit in VS Code</span>
                </Button>
              )}

              <Button
                size="sm"
                variant="outline"
                onClick={handleClearChat}
                className="h-7 w-7 p-0 rounded-lg border-white/10 text-white/40 hover:text-white hover:bg-white/10 cursor-pointer"
                title="Clear Chat History"
              >
                <Trash2 size={12} />
              </Button>
            </div>
          </div>

          {/* Chat Messages Scrollable History */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 font-sans text-xs sm:text-sm">
            {messages.map((msg) => {
              const isAi = msg.sender === 'assistant';
              const isApplied = appliedMsgIds.has(msg.id);
              const isApplying = applyingId === msg.id;

              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${isAi ? 'justify-start' : 'justify-end'} group animate-fadeIn`}
                >
                  {/* AI Avatar */}
                  {isAi && (
                    <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 shrink-0 mt-0.5">
                      <Sparkles size={13} />
                    </div>
                  )}

                  {/* Message Bubble */}
                  <div
                    className={`relative max-w-[85%] rounded-2xl p-3.5 leading-relaxed shadow-lg ${
                      isAi
                        ? 'bg-[#10182b] border border-white/10 text-white/90'
                        : 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white font-medium border border-blue-400/30'
                    }`}
                  >
                    {/* Header info */}
                    <div className="flex items-center justify-between gap-3 text-[9px] uppercase tracking-wider mb-1.5 opacity-60 font-mono">
                      <span>{isAi ? 'AGY Autonomous Agent' : 'You'}</span>
                      <div className="flex items-center gap-2">
                        {msg.repoContext && <span>[{msg.repoContext}]</span>}
                        <span>{msg.timestamp}</span>
                        {isAi && (
                          <button
                            type="button"
                            onClick={() => handleCopyText(msg.id, msg.text)}
                            className="hover:text-white transition cursor-pointer"
                            title="Copy message"
                          >
                            {copiedId === msg.id ? <Check size={10} className="text-emerald-400" /> : <Copy size={10} />}
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Message Body Markdown Content */}
                    <div className="prose prose-invert prose-xs max-w-none whitespace-pre-wrap font-sans">
                      {msg.text}
                    </div>

                    {/* If message proposes code changes on an active repo: AGY 1-Click Apply Action */}
                    {isAi && selectedRepo && (msg.targetFile || msg.proposedCode) && (
                      <div className="mt-3 pt-2.5 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5 text-[11px] text-white/70 font-mono">
                          <FileCode size={12} className="text-blue-400" />
                          <span>Target: {msg.targetFile || 'Source File'}</span>
                        </div>

                        <div className="flex items-center gap-2">
                          {msg.targetFile && msg.proposedCode && (
                            <Button
                              size="sm"
                              onClick={() => void handleApplyCodeFix(msg.id, msg.targetFile!, msg.proposedCode!)}
                              disabled={isApplied || isApplying}
                              className={`h-6 px-2.5 text-[10px] font-bold rounded-md gap-1 transition ${
                                isApplied
                                  ? 'bg-emerald-600/30 border border-emerald-500/50 text-emerald-300'
                                  : 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-md cursor-pointer'
                              }`}
                            >
                              {isApplied ? (
                                <>
                                  <Check size={11} className="text-emerald-400" />
                                  <span>Applied to Disk!</span>
                                </>
                              ) : isApplying ? (
                                <span>Applying...</span>
                              ) : (
                                <>
                                  <Play size={10} />
                                  <span>Apply Changes (1-Click)</span>
                                </>
                              )}
                            </Button>
                          )}

                          <Button
                            size="sm"
                            onClick={() => setViewState('vscode')}
                            className="h-6 px-2.5 text-[10px] font-bold bg-blue-600 hover:bg-blue-500 text-white rounded-md gap-1 cursor-pointer"
                          >
                            <Code2 size={11} />
                            <span>Open in VS Code</span>
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* User Avatar */}
                  {!isAi && (
                    <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600/30 text-indigo-300 border border-indigo-500/40 shrink-0 mt-0.5 font-bold text-xs">
                      U
                    </div>
                  )}
                </div>
              );
            })}

            {/* AI Typing Indicator */}
            {isTyping && (
              <div className="flex gap-3 justify-start animate-fadeIn">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 shrink-0">
                  <Sparkles size={13} className="animate-spin text-blue-400" />
                </div>
                <div className="rounded-2xl bg-[#10182b] border border-white/10 px-4 py-3 text-xs text-blue-300 flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-blue-400 animate-pulse" />
                  <span className="h-1.5 w-1.5 rounded-full bg-blue-400 animate-pulse delay-100" />
                  <span className="h-1.5 w-1.5 rounded-full bg-blue-400 animate-pulse delay-200" />
                  <span className="text-white/60 font-mono text-[11px] ml-1">AGY Agent Pipeline is reasoning & synthesizing code...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Chatbot Bottom Action Area & Input */}
          <div className="p-3 bg-[#080d1a]/90 border-t border-white/10 shrink-0 space-y-2">
            
            {/* Quick Action Suggestion Chips */}
            <div className="flex flex-wrap items-center gap-1.5 overflow-x-auto pb-0.5">
              {selectedRepo ? (
                <>
                  <button
                    type="button"
                    onClick={() => void handleSendMessage('Suggest enhancements and refactoring for this code')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-blue-600/20 hover:border-blue-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <Zap size={11} className="text-yellow-400" />
                    <span>Suggest Enhancements</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleSendMessage('Generate a unit test suite covering edge cases')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-purple-600/20 hover:border-purple-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <FlaskConicalIcon size={11} className="text-purple-400" />
                    <span>Generate Unit Tests</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleSendMessage('Explain the algorithm and code line-by-line')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-emerald-600/20 hover:border-emerald-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <FileTextIcon size={11} className="text-emerald-400" />
                    <span>Explain Algorithm</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setViewState('vscode')}
                    className="flex items-center gap-1 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 border border-blue-500/40 px-2.5 py-1 text-[11px] text-blue-300 transition cursor-pointer ml-auto"
                  >
                    <Code2 size={11} />
                    <span>Open in VS Code</span>
                  </button>
                </>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => void handleSendMessage('Introduce what you can do across all my repositories')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-blue-600/20 hover:border-blue-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <Sparkles size={11} className="text-blue-400" />
                    <span>What Can You Do?</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleSendMessage('List all my repositories and their technology stacks')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-cyan-600/20 hover:border-cyan-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <FolderGit2 size={11} className="text-cyan-400" />
                    <span>List All Repositories</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleSendMessage('Search all codebases for security and error handling')}
                    className="flex items-center gap-1 rounded-lg bg-white/5 hover:bg-red-600/20 hover:border-red-500/40 border border-white/10 px-2.5 py-1 text-[11px] text-white/80 transition cursor-pointer"
                  >
                    <ShieldAlert size={11} className="text-red-400" />
                    <span>Security Audit</span>
                  </button>
                </>
              )}
            </div>

            {/* Input Form */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSendMessage();
              }}
              className="relative flex items-center"
            >
              <input
                type="text"
                value={inputPrompt}
                onChange={(e) => setInputPrompt(e.target.value)}
                placeholder={
                  selectedRepo
                    ? `Ask AGY Agent to edit, enhance, or refactor ${selectedRepo.full_name}...`
                    : 'Ask AGY Autonomous Agent across all repositories or generate code...'
                }
                className="w-full rounded-xl border border-white/15 bg-black/60 py-3 pl-4 pr-12 text-xs sm:text-sm text-white placeholder:text-white/40 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 font-sans"
              />
              <button
                type="submit"
                disabled={isTyping || !inputPrompt.trim()}
                className="absolute right-2 flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white hover:bg-blue-500 transition disabled:opacity-40 cursor-pointer shadow-md"
                title="Send Message"
              >
                <Send size={13} />
              </button>
            </form>
          </div>
        </Card>
      </div>
    </div>
  );
}

function FlaskConicalIcon(props: any) {
  return <Sparkles {...props} />;
}

function FileTextIcon(props: any) {
  return <FileCode {...props} />;
}
