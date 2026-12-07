'use client';

import { useState, useEffect, useMemo, useCallback } from 'react';
import {
  FolderGit2,
  FileCode,
  FileText,
  Code2,
  ArrowLeft,
  GitBranch,
  CheckCircle2,
  Sparkles,
  Zap,
  Play,
  Copy,
  Check,
  Search,
  Layers,
  Cpu,
  ShieldCheck,
  Send,
  Trash2,
  Bot,
  ExternalLink,
  BookOpen,
  RefreshCw,
} from 'lucide-react';
import {
  fetchRepositoryFiles,
  fetchFileContent,
  fetchRepositorySummary,
  sendChat,
  applyFileFix,
  queueScan,
  syncRepository,
} from '../lib/api';
import type { FileSummary, ProjectSummary, Repository } from '../lib/types';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { FileTreeView } from './file-tree-view';

interface RepositoryOverviewProps {
  repository: Repository;
  onBack: () => void;
  onOpenVSCode: () => void;
}

type Message = {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  timestamp: string;
};

function cleanDisplayPath(rawPath: string, repoFullName: string): string {
  let p = rawPath.replace(/\\/g, '/');
  const repoSlug = repoFullName.replace('/', '__');
  if (p.startsWith(`repositories/${repoSlug}/`)) {
    p = p.substring(`repositories/${repoSlug}/`.length);
  } else if (p.startsWith('repositories/')) {
    const parts = p.split('/');
    if (parts.length > 2) {
      p = parts.slice(2).join('/');
    }
  }
  return p;
}

export function RepositoryOverview({ repository, onBack, onOpenVSCode }: RepositoryOverviewProps) {
  const [files, setFiles] = useState<FileSummary[]>([]);
  const [loadingFiles, setLoadingFiles] = useState(true);
  const [fileSearch, setFileSearch] = useState('');
  const [summary, setSummary] = useState<ProjectSummary | null>(null);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  // README State
  const [readmeContent, setReadmeContent] = useState<string>('');
  const [loadingReadme, setLoadingReadme] = useState<boolean>(true);
  const [readmePath, setReadmePath] = useState<string>('README.md');
  const [copiedReadme, setCopiedReadme] = useState<boolean>(false);

  // Selected File Quick Preview
  const [previewFile, setPreviewFile] = useState<string | null>(null);
  const [previewContent, setPreviewContent] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState<boolean>(false);

  // Active Tab: 'readme' | 'files' | 'ai'
  const [activeTab, setActiveTab] = useState<'readme' | 'files' | 'ai'>('readme');

  // AI Copilot for this repository
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'repo-init',
      sender: 'assistant',
      text:
        `### 🤖 AGY Copilot for \`${repository.full_name}\`\n\n` +
        `I am actively analyzing **\`${repository.full_name}\`** (Path: \`${repository.local_path}\`).\n\n` +
        `- Ask me to explain any file or algorithm line-by-line.\n` +
        `- Request automated refactoring, defensive input validation, or unit tests.\n` +
        `- Click **\`⚡ Edit in VS Code Playground\`** to open the real in-browser IDE!`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [inputPrompt, setInputPrompt] = useState('');
  const [isTyping, setIsTyping] = useState(false);

  const loadData = useCallback(async () => {
    setLoadingFiles(true);
    setLoadingReadme(true);
    try {
      const [filesData, summaryData] = await Promise.all([
        fetchRepositoryFiles(repository.id).catch(() => []),
        fetchRepositorySummary(repository.id).catch(() => null),
      ]);

      setFiles(filesData || []);
      if (summaryData) setSummary(summaryData);

      // Find top-level or main README file
      const readmeFile = filesData?.find((f) => {
        const cleaned = cleanDisplayPath(f.path, repository.full_name).toLowerCase();
        return cleaned === 'readme.md' || cleaned === 'readme';
      }) || filesData?.find((f) => f.path.toLowerCase().endsWith('readme.md'));

      if (readmeFile) {
        setReadmePath(readmeFile.path);
        const fileData = await fetchFileContent(repository.id, readmeFile.path).catch(() => null);
        if (fileData?.content) {
          setReadmeContent(fileData.content);
        }
      } else {
        // Generate fallback README from repository metadata
        const generatedReadme =
          `# ${repository.full_name}\n\n` +
          `> Synchronized local workspace repository at \`${repository.local_path}\`\n\n` +
          `## Overview\n` +
          `${repository.summary || 'Full codebase synchronized with AST syntax indexing and AI code intelligence.'}\n\n` +
          `## Technology Stack\n` +
          Object.entries(repository.language_summary || {})
            .map(([lang, count]) => `- **${lang}**: ${count} file${Number(count) > 1 ? 's' : ''}`)
            .join('\n') +
          `\n\n## Available Actions\n` +
          `- ⚡ Click **Edit Files in VS Code Playground** to view and modify all source files.\n` +
          `- 🤖 Use the **AI Copilot** tab to request automated refactoring and unit test generation.\n`;
        setReadmeContent(generatedReadme);
      }
    } catch {
      // Fallback
    } finally {
      setLoadingFiles(false);
      setLoadingReadme(false);
    }
  }, [repository]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Sync from GitHub Action
  async function handleSyncFromGitHub() {
    setIsSyncing(true);
    setSyncMessage('Pulling latest commits from GitHub...');
    try {
      await syncRepository(repository.id);
      setSyncMessage('Synchronizing files & indexing AST symbols...');
      await loadData();
      setIsSyncing(false);
      setSyncMessage('✓ 100% In Sync with GitHub');
      setTimeout(() => setSyncMessage(null), 3000);
    } catch (err: any) {
      setIsSyncing(false);
      setSyncMessage(`⚠️ Sync error: ${err?.message || err}`);
    }
  }

  // Load Preview when clicking a file
  async function handleSelectFile(filePath: string) {
    if (previewFile === filePath) {
      setPreviewFile(null);
      setPreviewContent(null);
      return;
    }
    setPreviewFile(filePath);
    setLoadingPreview(true);
    try {
      const data = await fetchFileContent(repository.id, filePath);
      setPreviewContent(data.content);
    } catch {
      setPreviewContent('// Failed to load file content from disk.');
    } finally {
      setLoadingPreview(false);
    }
  }

  // Handle AI Chat for this repository
  async function handleSendRepoChat(promptToSend?: string) {
    const text = (promptToSend || inputPrompt).trim();
    if (!text || isTyping) return;

    const userMsg: Message = {
      id: `user-${Date.now()}`,
      sender: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInputPrompt('');
    setIsTyping(true);

    try {
      const res = await sendChat(repository.id, text);
      const aiMsg: Message = {
        id: `ai-${Date.now()}`,
        sender: 'assistant',
        text: res.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (e: any) {
      const errMessage: Message = {
        id: `err-${Date.now()}`,
        sender: 'assistant',
        text: `⚠️ **Error**: ${e?.message || String(e)}`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errMessage]);
    } finally {
      setIsTyping(false);
    }
  }

  function handleCopyReadme() {
    void navigator.clipboard.writeText(readmeContent);
    setCopiedReadme(true);
    setTimeout(() => setCopiedReadme(false), 2000);
  }

  const filteredFiles = useMemo(() => {
    if (!fileSearch.trim()) return files;
    const q = fileSearch.toLowerCase();
    return files.filter(
      (f) =>
        f.path.toLowerCase().includes(q) ||
        cleanDisplayPath(f.path, repository.full_name).toLowerCase().includes(q) ||
        (f.language && f.language.toLowerCase().includes(q))
    );
  }, [files, fileSearch, repository.full_name]);

  const languagesList = Object.entries(repository.language_summary || {});
  const githubUrl = `https://github.com/${repository.full_name}`;

  return (
    <div className="space-y-4 animate-fadeIn">
      {/* ── Top Breadcrumb & Action Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-white/10 bg-[#0c1324]/90 p-4 shadow-xl backdrop-blur-xl">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={onBack}
            className="h-8 px-2.5 rounded-xl border-white/15 bg-white/5 hover:bg-white/10 text-white/80 hover:text-white text-xs gap-1.5 cursor-pointer"
          >
            <ArrowLeft size={13} />
            <span>All Repositories</span>
          </Button>

          <div className="h-4 w-px bg-white/10 hidden sm:block" />

          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <FolderGit2 size={16} className="text-blue-400 shrink-0" />
              <h1 className="text-sm sm:text-base font-bold text-white font-mono truncate">
                {repository.full_name}
              </h1>
              
              <a
                href={githubUrl}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1 rounded-md bg-white/5 hover:bg-white/10 border border-white/10 px-1.5 py-0.5 text-[10px] text-blue-300 hover:text-white transition font-mono"
                title="View on GitHub"
              >
                <span>GitHub</span>
                <ExternalLink size={10} />
              </a>

              <Badge variant="outline" className="text-[10px] font-mono border-white/15 text-white/60 bg-white/5">
                <GitBranch size={10} className="mr-1" />
                <span>{repository.default_branch || 'main'}</span>
              </Badge>

              <Badge variant="default" className="text-[10px] uppercase font-mono px-1.5 py-0">
                {repository.scan_status}
              </Badge>
            </div>
            
            <p className="text-[11px] text-white/50 truncate mt-0.5 font-mono">
              Local Path: <span className="text-white/70">{repository.local_path}</span>
            </p>
          </div>
        </div>

        {/* Primary Actions: GitHub Sync & VS Code Studio */}
        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleSyncFromGitHub()}
            disabled={isSyncing}
            className="h-9 px-3 rounded-xl border-white/15 bg-white/5 hover:bg-white/10 text-white text-xs gap-1.5 cursor-pointer shadow-md"
            title="Pull latest files from GitHub"
          >
            <RefreshCw size={13} className={isSyncing ? 'animate-spin text-blue-400' : ''} />
            <span>{isSyncing ? 'Syncing...' : 'Sync from GitHub'}</span>
          </Button>

          <Button
            onClick={onOpenVSCode}
            className="h-9 px-4 text-xs font-bold bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl shadow-lg shadow-blue-500/25 gap-2 cursor-pointer transition-all hover:scale-[1.02]"
          >
            <Code2 size={14} />
            <span>Edit Files in VS Code Playground ➔</span>
          </Button>
        </div>
      </div>

      {/* Sync Status Banner */}
      {syncMessage && (
        <div className="flex items-center gap-2 rounded-xl bg-blue-600/20 border border-blue-500/40 p-2.5 text-xs text-blue-200 animate-fadeIn">
          <Sparkles size={13} className="text-blue-400" />
          <span>{syncMessage}</span>
        </div>
      )}

      {/* ── Repository Metric Cards ── */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-white/10 bg-[#0c1324]/80 p-3 shadow-md">
          <div className="flex items-center justify-between text-white/50 text-[10px] uppercase font-mono">
            <span>Total Files</span>
            <FileCode size={13} className="text-blue-400" />
          </div>
          <p className="text-lg font-bold text-white mt-1">{files.length}</p>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#0c1324]/80 p-3 shadow-md">
          <div className="flex items-center justify-between text-white/50 text-[10px] uppercase font-mono">
            <span>Indexed Symbols</span>
            <Sparkles size={13} className="text-yellow-400" />
          </div>
          <p className="text-lg font-bold text-white mt-1">
            {summary
              ? summary.function_count + summary.class_count + summary.route_count
              : files.reduce((acc, f) => acc + (f.symbols_json ? Object.keys(f.symbols_json).length : 0), 0)}
          </p>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#0c1324]/80 p-3 shadow-md">
          <div className="flex items-center justify-between text-white/50 text-[10px] uppercase font-mono">
            <span>Languages</span>
            <Layers size={13} className="text-purple-400" />
          </div>
          <p className="text-lg font-bold text-white mt-1">{languagesList.length || 1}</p>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#0c1324]/80 p-3 shadow-md">
          <div className="flex items-center justify-between text-white/50 text-[10px] uppercase font-mono">
            <span>GitHub Status</span>
            <ShieldCheck size={13} className="text-emerald-400" />
          </div>
          <p className="text-sm font-bold text-emerald-400 mt-1">🟢 Synchronized</p>
        </div>
      </div>

      {/* ── Main Two-Column View: Left Files Explorer + Right README / AI Tab ── */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[360px_1fr]">
        
        {/* ── Left Column: Files Explorer ── */}
        <Card className="border-white/10 bg-[#0c1324]/85 shadow-xl flex flex-col h-[650px] overflow-hidden">
          <CardHeader className="p-3.5 pb-2 border-b border-white/5 shrink-0">
            <div className="flex items-center justify-between">
              <CardTitle className="text-xs font-bold uppercase tracking-wider text-white flex items-center gap-1.5">
                <FileCode size={13} className="text-blue-400" />
                <span>Files in Repository</span>
              </CardTitle>
              <Badge variant="outline" className="text-[9px] font-mono border-white/10 text-white/60">
                {files.length} items
              </Badge>
            </div>

            {/* Filter Files Input */}
            <div className="relative flex items-center mt-2.5">
              <Search size={11} className="absolute left-2.5 text-white/40" />
              <input
                type="text"
                value={fileSearch}
                onChange={(e) => setFileSearch(e.target.value)}
                placeholder="Filter files in repo..."
                className="w-full rounded-xl bg-black/40 py-1.5 pl-7 pr-2.5 text-xs text-white placeholder:text-white/30 border border-white/10 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </CardHeader>

          {/* Files List - Hierarchical Tree View */}
          <CardContent className="p-2 flex-1 overflow-hidden flex flex-col min-h-0">
            {loadingFiles ? (
              <div className="flex items-center justify-center p-8 text-xs text-white/40">
                <Sparkles size={14} className="animate-spin mr-2 text-blue-400" />
                <span>Loading repository hierarchy...</span>
              </div>
            ) : (
              <FileTreeView
                files={files}
                repositoryName={repository.full_name}
                selectedPath={previewFile}
                onSelectFile={(path) => void handleSelectFile(path)}
                searchQuery={fileSearch}
              />
            )}
          </CardContent>

          {/* Bottom VS Code Launcher Action */}
          <div className="p-2.5 border-t border-white/5 bg-black/20 shrink-0">
            <Button
              size="sm"
              variant="outline"
              onClick={onOpenVSCode}
              className="w-full h-7 text-[11px] font-bold border-blue-500/30 text-blue-300 hover:bg-blue-600/20 rounded-lg gap-1.5 cursor-pointer"
            >
              <Code2 size={12} />
              <span>Open Studio Explorer</span>
            </Button>
          </div>
        </Card>

        {/* ── Right Column: Project README & Live Code Intelligence ── */}
        <Card className="border-white/10 bg-[#0c1324]/90 shadow-2xl flex flex-col h-[650px] overflow-hidden backdrop-blur-xl">
          
          {/* Tab Navigation Header */}
          <div className="flex items-center justify-between border-b border-white/10 px-4 py-2.5 bg-[#080d1a]/80 shrink-0">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setActiveTab('readme');
                  setPreviewFile(null);
                }}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition cursor-pointer ${
                  activeTab === 'readme' && !previewFile
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-white/60 hover:text-white hover:bg-white/5'
                }`}
              >
                <BookOpen size={13} />
                <span>README.md</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('ai')}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition cursor-pointer ${
                  activeTab === 'ai'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-white/60 hover:text-white hover:bg-white/5'
                }`}
              >
                <Bot size={13} />
                <span>Repository AI Copilot</span>
              </button>

              {previewFile && (
                <Badge variant="default" className="text-[10px] font-mono bg-indigo-600/30 border-indigo-500/40 text-indigo-200">
                  Preview: {cleanDisplayPath(previewFile, repository.full_name)}
                </Badge>
              )}
            </div>

            <div className="flex items-center gap-2">
              {activeTab === 'readme' && !previewFile && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleCopyReadme}
                  className="h-7 text-[10px] px-2.5 border-white/10 text-white/60 hover:text-white hover:bg-white/10 rounded-lg gap-1 cursor-pointer"
                >
                  {copiedReadme ? <Check size={11} className="text-emerald-400" /> : <Copy size={11} />}
                  <span>{copiedReadme ? 'Copied' : 'Copy'}</span>
                </Button>
              )}

              <Button
                size="sm"
                onClick={onOpenVSCode}
                className="h-7 px-3 text-[10px] font-bold bg-blue-600 hover:bg-blue-500 text-white rounded-lg gap-1.5 cursor-pointer shadow-md"
              >
                <Code2 size={11} />
                <span>Edit in VS Code</span>
              </Button>
            </div>
          </div>

          {/* Main Tab Content */}
          <div className="flex-1 overflow-y-auto p-5 font-sans">
            
            {/* 1. File Quick Preview (If file clicked from left list) */}
            {previewFile ? (
              <div className="space-y-3 animate-fadeIn">
                <div className="flex items-center justify-between pb-2 border-b border-white/10">
                  <div className="flex items-center gap-2 font-mono text-xs text-white">
                    <FileCode size={14} className="text-blue-400" />
                    <span>{cleanDisplayPath(previewFile, repository.full_name)}</span>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setPreviewFile(null);
                      setPreviewContent(null);
                    }}
                    className="h-6 text-[10px] px-2 border-white/10 text-white/50 hover:text-white"
                  >
                    Close Preview
                  </Button>
                </div>

                {loadingPreview ? (
                  <div className="p-8 text-center text-xs text-white/40">
                    <Sparkles size={14} className="animate-spin inline mr-2 text-blue-400" />
                    <span>Loading file content...</span>
                  </div>
                ) : (
                  <pre className="rounded-xl bg-black/60 p-4 text-xs font-mono text-white/90 overflow-x-auto border border-white/10 leading-relaxed whitespace-pre-wrap">
                    {previewContent}
                  </pre>
                )}
              </div>
            ) : activeTab === 'readme' ? (
              /* 2. Project README.md Viewer */
              <div className="prose prose-invert prose-sm max-w-none animate-fadeIn space-y-4">
                {loadingReadme ? (
                  <div className="flex items-center justify-center p-12 text-xs text-white/40">
                    <Sparkles size={14} className="animate-spin mr-2 text-blue-400" />
                    <span>Loading project README.md...</span>
                  </div>
                ) : (
                  <div className="rounded-2xl bg-[#080d1a]/50 p-6 border border-white/10 shadow-inner leading-relaxed">
                    <div className="whitespace-pre-wrap font-sans text-xs sm:text-sm text-white/90">
                      {readmeContent}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              /* 3. Repository AI Copilot */
              <div className="flex flex-col h-full space-y-3 animate-fadeIn">
                <div className="flex-1 overflow-y-auto space-y-3 pr-1">
                  {messages.map((msg) => {
                    const isAi = msg.sender === 'assistant';
                    return (
                      <div
                        key={msg.id}
                        className={`flex gap-3 ${isAi ? 'justify-start' : 'justify-end'} animate-fadeIn`}
                      >
                        {isAi && (
                          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 shrink-0 mt-0.5">
                            <Sparkles size={13} />
                          </div>
                        )}
                        <div
                          className={`max-w-[85%] rounded-2xl p-3.5 leading-relaxed shadow-lg ${
                            isAi
                              ? 'bg-[#10182b] border border-white/10 text-white/90'
                              : 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white font-medium border border-blue-400/30'
                          }`}
                        >
                          <div className="text-[9px] uppercase tracking-wider mb-1 opacity-60 font-mono flex justify-between">
                            <span>{isAi ? 'AGY Copilot' : 'You'}</span>
                            <span>{msg.timestamp}</span>
                          </div>
                          <div className="prose prose-invert prose-xs max-w-none whitespace-pre-wrap font-sans">
                            {msg.text}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                  {isTyping && (
                    <div className="flex gap-3 justify-start animate-fadeIn">
                      <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 shrink-0">
                        <Sparkles size={13} className="animate-spin text-blue-400" />
                      </div>
                      <div className="rounded-2xl bg-[#10182b] border border-white/10 px-4 py-2.5 text-xs text-blue-300 flex items-center gap-2">
                        <span className="h-1.5 w-1.5 rounded-full bg-blue-400 animate-pulse" />
                        <span className="text-white/60 font-mono text-[11px]">AI Copilot is reasoning...</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Quick Prompts */}
                <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-white/10">
                  <button
                    type="button"
                    onClick={() => void handleSendRepoChat('Suggest enhancements and refactoring for this code')}
                    className="rounded-lg bg-white/5 hover:bg-blue-600/20 border border-white/10 px-2 py-1 text-[10px] text-white/80 transition cursor-pointer"
                  >
                    🚀 Suggest Enhancements
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSendRepoChat('Generate a unit test suite covering edge cases')}
                    className="rounded-lg bg-white/5 hover:bg-purple-600/20 border border-white/10 px-2 py-1 text-[10px] text-white/80 transition cursor-pointer"
                  >
                    🧪 Generate Unit Tests
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSendRepoChat('Explain how the algorithm and code work line-by-line')}
                    className="rounded-lg bg-white/5 hover:bg-emerald-600/20 border border-white/10 px-2 py-1 text-[10px] text-white/80 transition cursor-pointer"
                  >
                    🔍 Explain Algorithm
                  </button>
                </div>

                {/* Input Bar */}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleSendRepoChat();
                  }}
                  className="relative flex items-center"
                >
                  <input
                    type="text"
                    value={inputPrompt}
                    onChange={(e) => setInputPrompt(e.target.value)}
                    placeholder={`Ask about ${repository.full_name}, request code refactoring or test cases...`}
                    className="w-full rounded-xl border border-white/15 bg-black/60 py-2.5 pl-3.5 pr-10 text-xs text-white placeholder:text-white/40 focus:border-blue-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={isTyping || !inputPrompt.trim()}
                    className="absolute right-1.5 flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600 text-white hover:bg-blue-500 transition disabled:opacity-40 cursor-pointer shadow-md"
                  >
                    <Send size={12} />
                  </button>
                </form>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
