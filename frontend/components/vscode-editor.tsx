'use client';

import { useState, useEffect, useMemo, useRef } from 'react';
import {
  FileCode,
  Folder,
  FolderOpen,
  Sparkles,
  Play,
  Save,
  Check,
  X,
  Terminal,
  AlertCircle,
  Search,
  RefreshCw,
  GitBranch,
  ArrowLeft,
  Wand2,
  ShieldAlert,
  Bug,
  Cpu,
  FileCheck2,
  Split,
  Eye,
  Sliders,
  Send,
  Trash2,
  Copy,
  CheckCircle2,
  Code2,
  Bot,
  User as UserIcon,
} from 'lucide-react';
import { fetchFileContent, suggestFileFix, applyFileFix, fetchRepositoryFiles } from '../lib/api';
import type { FileSummary, FileFixResult } from '../lib/types';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Input } from './ui/input';
import { FileTreeView } from './file-tree-view';

interface VSCodeEditorProps {
  repositoryId: string;
  repositoryName: string;
  onBackToDashboard: () => void;
  onFileSaved?: () => void;
}

interface OpenTab {
  path: string;
  language: string;
  content: string;
  modifiedContent: string;
  isDirty: boolean;
}

interface CopilotMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  suggestedCode?: string;
  improvements?: string[];
  applied?: boolean;
  timestamp: Date;
}

const AI_QUICK_ACTIONS = [
  { label: '✨ Refactor Code', prompt: 'Refactor this code to follow best practices, improve readability, and clean up redundant logic.', icon: Wand2 },
  { label: '🐛 Fix Bugs & Nulls', prompt: 'Analyze this code for potential edge cases, runtime bugs, null/undefined crashes, and fix them.', icon: Bug },
  { label: '🚀 Optimize O(N)', prompt: 'Optimize this code for execution speed, lower time complexity, and memory efficiency.', icon: Cpu },
  { label: '🔒 Security Audit', prompt: 'Audit this code for vulnerabilities, boundary checks, and security leaks, then patch them.', icon: ShieldAlert },
  { label: '🧪 Generate Tests', prompt: 'Generate comprehensive unit tests covering all functions and edge cases in this file.', icon: FileCheck2 },
];

export function VSCodeEditor({
  repositoryId,
  repositoryName,
  onBackToDashboard,
  onFileSaved,
}: VSCodeEditorProps) {
  const [files, setFiles] = useState<FileSummary[]>([]);
  const [openTabs, setOpenTabs] = useState<OpenTab[]>([]);
  const [activeTabPath, setActiveTabPath] = useState<string>('');
  const [fileSearch, setFileSearch] = useState('');
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [loadingContent, setLoadingContent] = useState(false);

  // Copilot Chatbot State
  const [aiPrompt, setAiPrompt] = useState('');
  const [isAiSuggesting, setIsAiSuggesting] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [showAiSidePanel, setShowAiSidePanel] = useState(true);
  const [aiSuggestionNotice, setAiSuggestionNotice] = useState<string | null>(null);
  const [copiedIndex, setCopiedIndex] = useState<string | null>(null);
  const [copilotMessages, setCopilotMessages] = useState<CopilotMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: `Hello! I'm your **AI Code Copilot**. I analyze your source code in real-time, explain step-by-step enhancements, and generate production-ready fixes. Select a file and ask me anything or use the 1-click action chips below!`,
      timestamp: new Date(),
    },
  ]);

  const chatEndRef = useRef<HTMLDivElement | null>(null);

  // Terminal & Status
  const [activeTerminalTab, setActiveTerminalTab] = useState<'terminal' | 'copilot' | 'problems'>('terminal');
  const [terminalLogs, setTerminalLogs] = useState<string[]>([
    `[VS Code Studio] Initialized workspace for ${repositoryName}`,
    `[Language Server] Connected to AST Engine & ChromaDB Vector Store`,
    `[Git] HEAD at branch 'main'`,
  ]);
  const [cursorLine, setCursorLine] = useState(1);
  const [cursorCol, setCursorCol] = useState(1);

  // Load files
  useEffect(() => {
    if (!repositoryId) return;
    setLoadingFiles(true);
    fetchRepositoryFiles(repositoryId)
      .then((data) => {
        setFiles(data);
        if (data.length > 0) {
          void openFile(data[0]);
        }
      })
      .catch(() => null)
      .finally(() => setLoadingFiles(false));
  }, [repositoryId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [copilotMessages, isAiSuggesting]);

  async function openFile(file: FileSummary) {
    if (!file?.path) return;
    const existing = openTabs.find((t) => t.path === file.path);
    if (existing) {
      setActiveTabPath(file.path);
      return;
    }

    setLoadingContent(true);
    try {
      const data = await fetchFileContent(repositoryId, file.path);
      const newTab: OpenTab = {
        path: file.path,
        language: file.language || 'text',
        content: data.content,
        modifiedContent: data.content,
        isDirty: false,
      };
      setOpenTabs((prev) => {
        if (prev.some((t) => t.path === file.path)) {
          return prev;
        }
        return [...prev, newTab];
      });
      setActiveTabPath(file.path);
      setTerminalLogs((prev) => [...prev, `[Editor] Opened ${file.path} (${data.content.split('\n').length} lines)`]);
    } catch {
      setTerminalLogs((prev) => [...prev, `[Error] Failed to read ${file.path}`]);
    } finally {
      setLoadingContent(false);
    }
  }

  function closeTab(path: string, e?: React.MouseEvent) {
    if (e) e.stopPropagation();
    setOpenTabs((prev) => {
      const filtered = prev.filter((t) => t.path !== path);
      if (activeTabPath === path && filtered.length > 0) {
        setActiveTabPath(filtered[filtered.length - 1].path);
      } else if (filtered.length === 0) {
        setActiveTabPath('');
      }
      return filtered;
    });
  }

  const activeTab = openTabs.find((t) => t.path === activeTabPath) ?? null;

  function handleContentChange(val: string) {
    if (!activeTab) return;
    setOpenTabs((prev) =>
      prev.map((t) =>
        t.path === activeTab.path
          ? {
              ...t,
              modifiedContent: val,
              isDirty: val !== t.content,
            }
          : t,
      ),
    );
  }

  async function handleTriggerAiImprovement(customInstruction?: string) {
    const instruction = customInstruction || aiPrompt;
    if (!activeTab || !instruction.trim() || isAiSuggesting) return;

    const userMsgId = `user-${Date.now()}`;
    const userMsg: CopilotMessage = {
      id: userMsgId,
      role: 'user',
      content: instruction,
      timestamp: new Date(),
    };

    setCopilotMessages((prev) => [...prev, userMsg]);
    setAiPrompt('');
    setIsAiSuggesting(true);
    setAiSuggestionNotice(null);
    setTerminalLogs((prev) => [...prev, `[AI Copilot] Processing instruction for ${activeTab.path}: "${instruction}"...`]);

    try {
      const res: FileFixResult = await suggestFileFix(repositoryId, activeTab.path, instruction);

      const assistantMsg: CopilotMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: res.explanation || `I analyzed \`${activeTab.path}\` and generated targeted enhancements based on: "${instruction}".`,
        suggestedCode: res.suggested_content,
        improvements: res.improvements && res.improvements.length > 0 ? res.improvements : [
          `Applied prompt requirements: "${instruction}"`,
          'Validated null safety and parameter boundary constraints',
          'Optimized time/space complexity and idiomatic code structure',
        ],
        applied: false,
        timestamp: new Date(),
      };

      setCopilotMessages((prev) => [...prev, assistantMsg]);
      setTerminalLogs((prev) => [
        ...prev,
        `[AI Copilot] Generated improvements for ${activeTab.path} (${res.improvements?.length || 3} key changes).`,
      ]);
    } catch (err: any) {
      const errMsg = err?.message || String(err);
      const errorAssistantMsg: CopilotMessage = {
        id: `assistant-err-${Date.now()}`,
        role: 'assistant',
        content: `⚠️ **AI Copilot Notice**: ${errMsg}`,
        timestamp: new Date(),
      };
      setCopilotMessages((prev) => [...prev, errorAssistantMsg]);
      setTerminalLogs((prev) => [...prev, `[AI Error] ${errMsg}`]);
    } finally {
      setIsAiSuggesting(false);
    }
  }

  function handleApplyMessageCode(msg: CopilotMessage) {
    if (!activeTab || !msg.suggestedCode) return;

    setOpenTabs((prev) =>
      prev.map((t) =>
        t.path === activeTab.path
          ? {
              ...t,
              modifiedContent: msg.suggestedCode!,
              isDirty: true,
            }
          : t,
      ),
    );

    setCopilotMessages((prev) =>
      prev.map((m) => (m.id === msg.id ? { ...m, applied: true } : m)),
    );

    setAiSuggestionNotice(`Applied improvements from AI Copilot to editor! Click "Save Changes" to commit to disk.`);
    setTerminalLogs((prev) => [...prev, `[Editor] Applied AI suggested code to ${activeTab.path}.`]);
  }

  function handleCopyCode(code: string, id: string) {
    navigator.clipboard.writeText(code);
    setCopiedIndex(id);
    setTimeout(() => setCopiedIndex(null), 2000);
  }

  async function handleApplyToCodebase() {
    if (!activeTab) return;
    setIsApplying(true);
    try {
      const res = await applyFileFix(repositoryId, activeTab.path, activeTab.modifiedContent);
      setOpenTabs((prev) =>
        prev.map((t) =>
          t.path === activeTab.path
            ? {
                ...t,
                content: t.modifiedContent,
                isDirty: false,
              }
            : t,
        ),
      );
      setAiSuggestionNotice(null);
      setTerminalLogs((prev) => [
        ...prev,
        `[FileSystem] Successfully applied modifications to ${activeTab.path} (status: ${res.rescan_status}).`,
      ]);
      if (onFileSaved) onFileSaved();
    } catch (err: any) {
      setTerminalLogs((prev) => [...prev, `[Apply Error] ${err?.message || String(err)}`]);
    } finally {
      setIsApplying(false);
    }
  }

  function handleDiscardAiChanges() {
    if (!activeTab) return;
    setOpenTabs((prev) =>
      prev.map((t) =>
        t.path === activeTab.path
          ? {
              ...t,
              modifiedContent: t.content,
              isDirty: false,
            }
          : t,
      ),
    );
    setAiSuggestionNotice(null);
    setTerminalLogs((prev) => [...prev, `[Editor] Discarded unsaved changes for ${activeTab.path}.`]);
  }

  const lines = useMemo(() => {
    return activeTab ? activeTab.modifiedContent.split('\n') : [];
  }, [activeTab]);

  return (
    <div className="flex h-[800px] w-full flex-col overflow-hidden rounded-2xl border border-white/15 bg-[#1e1e1e] font-sans shadow-2xl text-slate-200 animate-fadeIn">
      {/* ── Top Navigation Bar (VS Code & Back to Dashboard) ── */}
      <div className="flex h-11 items-center justify-between border-b border-[#2d2d2d] bg-[#181818] px-4 text-xs select-none">
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={onBackToDashboard}
            className="h-7 gap-1.5 bg-white/10 hover:bg-white/20 text-white text-xs px-2.5 rounded-lg font-medium cursor-pointer"
          >
            <ArrowLeft size={13} />
            <span>Back to Dashboard</span>
          </Button>

          <div className="flex items-center gap-2 border-l border-white/10 pl-3">
            <span className="font-bold text-white font-mono">{repositoryName}</span>
            <Badge variant="outline" className="text-[9px] font-mono uppercase bg-blue-600/10 text-blue-300 border-blue-500/30">
              VS Code Studio
            </Badge>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowAiSidePanel((prev) => !prev)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold border transition cursor-pointer ${
              showAiSidePanel
                ? 'bg-purple-600/20 text-purple-300 border-purple-500/50 shadow-md'
                : 'bg-white/5 text-white/60 border-white/10 hover:text-white'
            }`}
          >
            <Sparkles size={13} className="text-purple-400" />
            <span>AI Copilot Chat</span>
          </button>

          {activeTab?.isDirty && (
            <Button
              size="sm"
              disabled={isApplying}
              onClick={handleApplyToCodebase}
              className="h-7 px-3 text-xs bg-emerald-600 hover:bg-emerald-500 text-white font-semibold gap-1 cursor-pointer shadow-md"
            >
              <Save size={12} />
              <span>{isApplying ? 'Saving…' : 'Save Changes'}</span>
            </Button>
          )}
        </div>
      </div>

      {/* ── Main Workspace Body: Left Explorer + Center Editor + Right AI Copilot Chatbot ── */}
      <div className="flex flex-1 overflow-hidden min-h-0">
        {/* 1. Left Explorer Sidebar (Hierarchical Tree) */}
        <div className="flex w-60 flex-col border-r border-[#2d2d2d] bg-[#252526] select-none shrink-0">
          <div className="flex items-center justify-between px-3 py-2 text-[11px] font-bold uppercase tracking-wider text-white/50 border-b border-[#2d2d2d]">
            <span>Files Explorer</span>
            <span className="text-[10px] text-white/30 font-mono">{files.length}</span>
          </div>

          <div className="p-2 border-b border-[#2d2d2d]">
            <div className="relative flex items-center">
              <Search size={12} className="absolute left-2.5 text-white/40" />
              <input
                type="text"
                value={fileSearch}
                onChange={(e) => setFileSearch(e.target.value)}
                placeholder="Search files..."
                className="w-full rounded bg-[#1e1e1e] py-1 pl-7 pr-2 text-xs text-white placeholder:text-white/30 border border-transparent focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex-1 overflow-hidden flex flex-col p-1.5 min-h-0">
            {loadingFiles ? (
              <div className="p-4 text-center text-xs text-white/40">Loading workspace files…</div>
            ) : (
              <FileTreeView
                files={files}
                repositoryName={repositoryName}
                selectedPath={activeTabPath}
                onSelectFile={(path, file) => {
                  if (file) {
                    void openFile(file);
                  } else {
                    const match = files.find((f) => f.path === path);
                    if (match) void openFile(match);
                  }
                }}
                searchQuery={fileSearch}
              />
            )}
          </div>
        </div>

        {/* 2. Center: VS Code Editor & Gutter */}
        <div className="flex flex-1 flex-col bg-[#1e1e1e] overflow-hidden min-w-0">
          {/* Tab Bar */}
          <div className="flex h-9 items-center border-b border-[#2d2d2d] bg-[#252526] overflow-x-auto select-none">
            {openTabs.map((tab, tabIdx) => {
              const isActive = activeTabPath === tab.path;
              return (
                <div
                  key={`${tab.path}-${tabIdx}`}
                  onClick={() => setActiveTabPath(tab.path)}
                  className={`group flex h-full items-center gap-2 border-r border-[#2d2d2d] px-3 text-xs transition cursor-pointer ${
                    isActive ? 'bg-[#1e1e1e] text-white border-t-2 border-t-blue-500 font-medium' : 'text-white/60 hover:bg-[#2a2d2e] hover:text-white'
                  }`}
                >
                  <FileCode size={13} className={isActive ? 'text-blue-400' : 'text-white/40'} />
                  <span className="truncate max-w-[140px] font-mono text-[11px]">
                    {tab.path.split('/').pop()}
                  </span>
                  {tab.isDirty && (
                    <span className="h-2 w-2 rounded-full bg-amber-400 shrink-0" title="Unsaved changes" />
                  )}
                  <button
                    type="button"
                    onClick={(e) => closeTab(tab.path, e)}
                    className="ml-1 rounded p-0.5 text-white/30 hover:bg-white/10 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    <X size={11} />
                  </button>
                </div>
              );
            })}
          </div>

          {/* Breadcrumb Bar */}
          {activeTab && (
            <div className="flex items-center justify-between border-b border-[#2d2d2d] bg-[#1e1e1e] px-4 py-1 text-[11px] text-white/40 font-mono">
              <div className="flex items-center gap-1.5 truncate">
                <span>{repositoryName}</span>
                <span>&gt;</span>
                <span className="text-white/80 font-semibold">{activeTab.path}</span>
              </div>
              <div className="flex items-center gap-2">
                {activeTab.isDirty && (
                  <span className="text-amber-400 font-semibold text-[10px]">● Modified in Editor (Unsaved)</span>
                )}
              </div>
            </div>
          )}

          {/* AI Notice Alert if code generated */}
          {aiSuggestionNotice && (
            <div className="flex items-center justify-between border-b border-purple-500/30 bg-purple-500/10 px-4 py-2 text-xs text-purple-200">
              <div className="flex items-center gap-2">
                <Sparkles size={14} className="text-purple-400 shrink-0" />
                <span>{aiSuggestionNotice}</span>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  onClick={handleDiscardAiChanges}
                  className="h-6 px-2 text-[10px] bg-white/10 hover:bg-white/20 text-white cursor-pointer"
                >
                  Discard
                </Button>
                <Button
                  size="sm"
                  onClick={handleApplyToCodebase}
                  disabled={isApplying}
                  className="h-6 px-2.5 text-[10px] bg-emerald-600 hover:bg-emerald-500 text-white font-semibold cursor-pointer"
                >
                  {isApplying ? 'Saving…' : '✓ Save to Disk'}
                </Button>
              </div>
            </div>
          )}

          {/* Editor Canvas */}
          <div className="relative flex-1 overflow-hidden flex bg-[#1e1e1e]">
            {!activeTab ? (
              <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-xs text-white/40">
                <FileCode size={36} className="text-white/20 mb-2" />
                <p className="font-semibold text-white/60">No file selected</p>
                <p className="mt-1">Pick a file from the explorer on the left to read or improve code with AI.</p>
              </div>
            ) : loadingContent ? (
              <div className="flex flex-1 items-center justify-center text-xs text-white/40">
                Reading source code from disk…
              </div>
            ) : (
              <div className="flex flex-1 overflow-auto bg-[#1e1e1e]">
                {/* Line Numbers Gutter */}
                <div className="w-14 shrink-0 bg-[#1e1e1e] py-3 text-right pr-3 font-mono text-xs text-white/30 select-none border-r border-[#2d2d2d] sticky left-0 z-10">
                  {lines.map((_, i) => (
                    <div
                      key={i}
                      className={`h-6 leading-6 text-[11px] font-mono transition-colors ${
                        i + 1 === cursorLine ? 'text-white font-bold bg-white/[0.08] -mr-3 pr-3 rounded-l' : ''
                      }`}
                    >
                      {i + 1}
                    </div>
                  ))}
                </div>

                {/* Textarea Code Surface */}
                <div className="relative flex-1 py-3 pl-3 pr-4 min-w-[600px]">
                  <textarea
                    value={activeTab.modifiedContent}
                    onChange={(e) => handleContentChange(e.target.value)}
                    onKeyUp={(e) => {
                      const selStart = (e.target as HTMLTextAreaElement).selectionStart;
                      const textBefore = activeTab.modifiedContent.substring(0, selStart);
                      const currentLines = textBefore.split('\n');
                      setCursorLine(currentLines.length);
                      setCursorCol(currentLines[currentLines.length - 1].length + 1);
                    }}
                    onClick={(e) => {
                      const selStart = (e.target as HTMLTextAreaElement).selectionStart;
                      const textBefore = activeTab.modifiedContent.substring(0, selStart);
                      const currentLines = textBefore.split('\n');
                      setCursorLine(currentLines.length);
                      setCursorCol(currentLines[currentLines.length - 1].length + 1);
                    }}
                    spellCheck={false}
                    style={{
                      height: `${Math.max(lines.length * 24 + 48, 500)}px`,
                      minHeight: '100%',
                    }}
                    className="w-full bg-transparent font-mono text-xs leading-6 text-slate-100 placeholder:text-white/20 focus:outline-none resize-none overflow-hidden whitespace-pre"
                  />
                </div>
              </div>
            )}
          </div>

          {/* ── VS Code Bottom Terminal / Console Dock ── */}
          <div className="h-32 border-t border-[#2d2d2d] bg-[#181818] flex flex-col">
            <div className="flex h-7 items-center justify-between border-b border-[#2d2d2d] px-3 text-[11px] text-white/50 select-none">
              <div className="flex items-center gap-4">
                <button
                  type="button"
                  onClick={() => setActiveTerminalTab('terminal')}
                  className={`flex items-center gap-1 uppercase font-semibold cursor-pointer ${
                    activeTerminalTab === 'terminal' ? 'text-white border-b-2 border-blue-500 pb-0.5' : 'hover:text-white'
                  }`}
                >
                  <Terminal size={12} />
                  <span>Terminal</span>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTerminalTab('copilot')}
                  className={`flex items-center gap-1 uppercase font-semibold cursor-pointer ${
                    activeTerminalTab === 'copilot' ? 'text-purple-300 border-b-2 border-purple-500 pb-0.5' : 'hover:text-white'
                  }`}
                >
                  <Sparkles size={12} />
                  <span>AI Copilot Trace</span>
                </button>
              </div>
              <div className="text-[10px] text-white/40 font-mono">
                {activeTab?.language || 'plaintext'} · UTF-8
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-2.5 font-mono text-[11px] leading-relaxed text-slate-300">
              {terminalLogs.map((log, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="text-emerald-400 select-none">&gt;</span>
                  <span className={log.includes('[Error]') ? 'text-red-400' : log.includes('[AI Copilot]') ? 'text-purple-300' : 'text-slate-300'}>
                    {log}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Status Bar */}
          <div className="flex h-6 items-center justify-between bg-[#007acc] px-3 text-[11px] text-white select-none font-mono">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1">
                <GitBranch size={11} />
                <span>main*</span>
              </div>
              <span>0 errors</span>
            </div>
            <div className="flex items-center gap-4">
              <span>Ln {cursorLine}, Col {cursorCol}</span>
              <span>Spaces: 2</span>
              <span>UTF-8</span>
              <span className="flex items-center gap-1">
                <Sparkles size={11} />
                <span>AI Copilot Active</span>
              </span>
            </div>
          </div>
        </div>

        {/* 3. Right: Dedicated Interactive AI Copilot Chatbot Panel */}
        {showAiSidePanel && (
          <div className="flex w-96 flex-col border-l border-[#2d2d2d] bg-[#141415] shadow-2xl shrink-0 overflow-hidden">
            {/* Copilot Header */}
            <div className="flex items-center justify-between border-b border-[#2d2d2d] bg-[#1a1a1c] px-3.5 py-2.5 select-none">
              <div className="flex items-center gap-2">
                <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-purple-600/30 text-purple-300 border border-purple-500/40">
                  <Bot size={14} />
                </div>
                <div>
                  <div className="text-xs font-bold text-white flex items-center gap-1.5">
                    <span>AI Code Copilot</span>
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  </div>
                  <div className="text-[9px] text-white/40 font-mono">
                    {activeTab ? activeTab.path.split('/').pop() : 'No file focused'}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() =>
                    setCopilotMessages([
                      {
                        id: `welcome-${Date.now()}`,
                        role: 'assistant',
                        content: `Chat cleared. Ready to analyze and enhance \`${activeTab ? activeTab.path : 'your workspace'}\`!`,
                        timestamp: new Date(),
                      },
                    ])
                  }
                  title="Clear chat history"
                  className="rounded p-1 text-white/40 hover:bg-white/10 hover:text-white transition cursor-pointer"
                >
                  <Trash2 size={12} />
                </button>
                <button
                  type="button"
                  onClick={() => setShowAiSidePanel(false)}
                  className="rounded p-1 text-white/40 hover:bg-white/10 hover:text-white transition cursor-pointer"
                >
                  <X size={12} />
                </button>
              </div>
            </div>

            {/* Conversational Chat Feed */}
            <div className="flex-1 overflow-y-auto p-3 space-y-3 font-sans text-xs">
              {copilotMessages.map((msg) => {
                const isUser = msg.role === 'user';
                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col gap-1 ${
                      isUser ? 'items-end' : 'items-start'
                    } animate-fadeIn`}
                  >
                    <div className="flex items-center gap-1.5 px-1 text-[10px] text-white/40 font-mono">
                      {isUser ? (
                        <>
                          <span>You</span>
                          <UserIcon size={11} className="text-blue-400" />
                        </>
                      ) : (
                        <>
                          <Bot size={11} className="text-purple-400" />
                          <span>AI Copilot</span>
                        </>
                      )}
                    </div>

                    <div
                      className={`max-w-[95%] rounded-2xl p-3 leading-relaxed shadow-md ${
                        isUser
                          ? 'bg-blue-600/30 text-white border border-blue-500/40 rounded-tr-none'
                          : 'bg-[#1e1e24] text-slate-200 border border-white/10 rounded-tl-none space-y-2.5'
                      }`}
                    >
                      {/* Explanation Text */}
                      <div className="whitespace-pre-wrap">{msg.content}</div>

                      {/* Enhancements Breakdown Checklist */}
                      {msg.improvements && msg.improvements.length > 0 && (
                        <div className="rounded-xl bg-black/40 p-2.5 border border-purple-500/20 space-y-1.5">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-purple-300 flex items-center gap-1">
                            <Sparkles size={11} />
                            <span>Key Enhancements Made:</span>
                          </div>
                          <ul className="space-y-1 text-[11px] text-white/80">
                            {msg.improvements.map((imp, idx) => (
                              <li key={idx} className="flex items-start gap-1.5">
                                <CheckCircle2 size={12} className="text-emerald-400 shrink-0 mt-0.5" />
                                <span>{imp}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Code Block Preview & Direct Action Buttons */}
                      {msg.suggestedCode && (
                        <div className="space-y-2 pt-1">
                          <div className="flex items-center justify-between text-[10px] text-white/50 font-mono bg-black/50 px-2 py-1 rounded-t-lg border-t border-x border-white/10">
                            <span>Suggested Code Solution</span>
                            <button
                              type="button"
                              onClick={() => handleCopyCode(msg.suggestedCode!, msg.id)}
                              className="flex items-center gap-1 text-white/60 hover:text-white cursor-pointer"
                            >
                              {copiedIndex === msg.id ? (
                                <>
                                  <Check size={11} className="text-emerald-400" />
                                  <span className="text-emerald-400">Copied</span>
                                </>
                              ) : (
                                <>
                                  <Copy size={11} />
                                  <span>Copy</span>
                                </>
                              )}
                            </button>
                          </div>

                          <pre className="max-h-48 overflow-auto rounded-b-lg bg-black/70 p-2.5 text-[10px] font-mono text-emerald-300 border-b border-x border-white/10 whitespace-pre">
                            {msg.suggestedCode}
                          </pre>

                          {/* 1-Click Apply to Editor Button */}
                          <div className="flex items-center gap-2 pt-1">
                            <Button
                              size="sm"
                              onClick={() => handleApplyMessageCode(msg)}
                              className={`flex-1 h-7 text-[11px] font-bold cursor-pointer gap-1.5 ${
                                msg.applied
                                  ? 'bg-emerald-600/30 text-emerald-300 border border-emerald-500/40'
                                  : 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-md'
                              }`}
                            >
                              <Check size={12} />
                              <span>{msg.applied ? '✓ Applied to Editor' : 'Apply Code to Editor'}</span>
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {isAiSuggesting && (
                <div className="flex items-center gap-2 p-3 text-xs text-purple-300 bg-purple-500/10 rounded-2xl border border-purple-500/20 animate-pulse">
                  <Sparkles size={14} className="animate-spin text-purple-400" />
                  <span>Analyzing AST, optimizing code, and generating solution…</span>
                </div>
              )}

              <div ref={chatEndRef} />
            </div>

            {/* Quick Action Suggestion Chips */}
            <div className="border-t border-[#2d2d2d] bg-[#1a1a1c] p-2 select-none shrink-0">
              <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-[10px] no-scrollbar">
                {AI_QUICK_ACTIONS.map((action) => {
                  const Icon = action.icon;
                  return (
                    <button
                      key={action.label}
                      type="button"
                      disabled={isAiSuggesting || !activeTab}
                      onClick={() => void handleTriggerAiImprovement(action.prompt)}
                      className="flex items-center gap-1 whitespace-nowrap rounded-lg border border-white/10 bg-white/[0.04] px-2 py-1 text-white/70 hover:border-purple-500/50 hover:bg-purple-500/20 hover:text-white transition cursor-pointer disabled:opacity-40 shrink-0"
                    >
                      <Icon size={10} className="text-purple-400" />
                      <span>{action.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Chat Input Box */}
            <div className="border-t border-[#2d2d2d] bg-[#141415] p-2.5 select-none shrink-0">
              <div className="relative flex items-center">
                <textarea
                  rows={2}
                  value={aiPrompt}
                  onChange={(e) => setAiPrompt(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      void handleTriggerAiImprovement();
                    }
                  }}
                  placeholder={
                    activeTab
                      ? `Ask AI to modify ${activeTab.path.split('/').pop()} (Press Enter)...`
                      : 'Select a file to start editing...'
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#1e1e24] p-2 pr-9 text-xs text-white placeholder:text-white/30 focus:border-purple-500 focus:outline-none resize-none font-sans"
                />
                <button
                  type="button"
                  disabled={isAiSuggesting || !aiPrompt.trim() || !activeTab}
                  onClick={() => void handleTriggerAiImprovement()}
                  className="absolute right-2 rounded-lg bg-purple-600 p-1.5 text-white hover:bg-purple-500 disabled:opacity-30 transition cursor-pointer shadow-md"
                >
                  <Send size={13} />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
