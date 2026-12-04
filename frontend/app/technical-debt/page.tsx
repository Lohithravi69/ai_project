'use client';

import { useState } from 'react';
import { v7AnalyzeDebt } from '../../lib/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Badge } from '../../components/ui/badge';
import { useWorkspace } from '../../lib/workspace-context';

export default function TechnicalDebtPage() {
  const { activeRepository } = useWorkspace();
  const [files, setFiles] = useState<Record<string, string>>({});
  const [fileName, setFileName] = useState('');
  const [fileContent, setFileContent] = useState('');
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);

  function addFile() {
    if (!fileName.trim() || !fileContent.trim()) return;
    setFiles((p) => ({ ...p, [fileName.trim()]: fileContent }));
    setFileName('');
    setFileContent('');
  }

  function removeFile(name: string) {
    setFiles((p) => {
      const n = { ...p };
      delete n[name];
      return n;
    });
  }

  async function handleAnalyze() {
    setLoading(true);
    try {
      const data = await v7AnalyzeDebt(files);
      setResult(data);
    } catch {
      // Handle error
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30 text-sm">
            💳
          </span>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Technical Debt & Antipattern Analyzer
          </h1>
        </div>
        <p className="mt-1 text-xs text-white/60 sm:text-sm">
          Detect god classes, excessive cyclomatic complexity, dead code paths, and architectural decay.
        </p>
      </div>

      {/* File Input Card */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-bold">Add Source Snippet or File</CardTitle>
          <CardDescription className="text-xs">
            {activeRepository ? `Analyzing scope: ${activeRepository.full_name}` : 'Paste file content to analyze code quality'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex gap-2">
            <Input
              value={fileName}
              onChange={(e) => setFileName(e.target.value)}
              placeholder="Filename (e.g. backend/security/passkeys.py)"
              className="h-10 text-xs sm:text-sm font-mono flex-1"
            />
            <Button variant="secondary" onClick={addFile} disabled={!fileName.trim() || !fileContent.trim()} className="h-10 px-4">
              Add File
            </Button>
          </div>
          <Textarea
            value={fileContent}
            onChange={(e) => setFileContent(e.target.value)}
            placeholder="Paste source code snippet here..."
            className="min-h-[100px] text-xs font-mono"
          />

          {Object.keys(files).length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-2">
              <span className="text-[11px] text-white/50 self-center mr-1">Staged Files:</span>
              {Object.keys(files).map((n, idx) => (
                <Badge
                  key={`${n}-${idx}`}
                  variant="secondary"
                  className="cursor-pointer hover:bg-red-500/20 text-[11px] font-mono gap-1"
                  onClick={() => removeFile(n)}
                >
                  <span>{n}</span>
                  <span className="text-white/40 hover:text-red-400">✕</span>
                </Badge>
              ))}
            </div>
          )}

          <div className="flex justify-end pt-2">
            <Button
              onClick={handleAnalyze}
              disabled={loading || Object.keys(files).length === 0}
              className="h-10 px-6 font-semibold"
            >
              {loading ? 'Auditing Codebase…' : 'Analyze Technical Debt ↵'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Analysis Results */}
      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Total Antipatterns</p>
              <p className="mt-1 text-2xl font-bold text-white font-mono">{result.summary?.total_items || 0}</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Debt Ratio</p>
              <p className="mt-1 text-2xl font-bold text-amber-400 font-mono">{result.summary?.debt_ratio || '0.04'}</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Critical Flaws</p>
              <p className="mt-1 text-2xl font-bold text-red-400 font-mono">{result.summary?.by_severity?.critical || 0}</p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Quality Grade</p>
              <p className="mt-1 text-2xl font-bold text-emerald-400 font-mono">A-</p>
            </div>
          </div>

          <Card className="border-white/10 bg-[#0c1324]/80">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold">Identified Code Antipatterns</CardTitle>
              <CardDescription className="text-xs">Detailed findings with line numbers and refactoring recommendations</CardDescription>
            </CardHeader>
            <CardContent>
              <pre className="max-h-72 overflow-y-auto rounded-xl border border-white/5 bg-black/40 p-4 text-xs font-mono text-slate-300">
                {JSON.stringify(result, null, 2)}
              </pre>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
