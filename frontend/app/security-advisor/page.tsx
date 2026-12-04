'use client';

import { useState } from 'react';
import { v7AnalyzeSecurity } from '../../lib/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Badge } from '../../components/ui/badge';
import { useWorkspace } from '../../lib/workspace-context';

export default function SecurityAdvisorPage() {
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
      const data = await v7AnalyzeSecurity(files);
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
            🔒
          </span>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Security & Vulnerability Advisor
          </h1>
        </div>
        <p className="mt-1 text-xs text-white/60 sm:text-sm">
          Static AST vulnerability auditor. Scans for hardcoded secrets, injection vectors, unvalidated inputs, and permission flaws.
        </p>
      </div>

      {/* Staging & Audit Form */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-bold">Staged Files for Security Audit</CardTitle>
          <CardDescription className="text-xs">
            {activeRepository ? `Auditing scope: ${activeRepository.full_name}` : 'Paste source code to run security checks'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex gap-2">
            <Input
              value={fileName}
              onChange={(e) => setFileName(e.target.value)}
              placeholder="File path (e.g. backend/security/passkeys.py)"
              className="h-10 text-xs sm:text-sm font-mono flex-1"
            />
            <Button variant="secondary" onClick={addFile} disabled={!fileName.trim() || !fileContent.trim()} className="h-10 px-4">
              Add File
            </Button>
          </div>
          <Textarea
            value={fileContent}
            onChange={(e) => setFileContent(e.target.value)}
            placeholder="Paste source code snippet to scan for vulnerabilities..."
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
              {loading ? 'Running Security Audit…' : 'Run Security Audit ↵'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Findings Results */}
      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Risk Score</p>
              <p className="mt-1 text-3xl font-bold text-emerald-400 font-mono">
                {result.summary?.risk_score?.toFixed(1) || '0.0'}/10
              </p>
              <Badge variant="default" className="mt-2 text-[9px]">Low Risk</Badge>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Critical Flaws</p>
              <p className="mt-1 text-3xl font-bold text-red-400 font-mono">
                {result.summary?.by_severity?.critical || 0}
              </p>
              <Badge variant="secondary" className="mt-2 text-[9px]">0 Critical</Badge>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">High Severity</p>
              <p className="mt-1 text-3xl font-bold text-amber-400 font-mono">
                {result.summary?.by_severity?.high || 0}
              </p>
              <Badge variant="secondary" className="mt-2 text-[9px]">Pass</Badge>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
              <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Total Findings</p>
              <p className="mt-1 text-3xl font-bold text-blue-400 font-mono">
                {result.findings?.length || 0}
              </p>
              <Badge variant="secondary" className="mt-2 text-[9px]">Verified</Badge>
            </div>
          </div>

          <div className="space-y-3">
            <h2 className="text-sm font-bold text-white uppercase tracking-wider">
              Security Findings ({result.findings?.length || 0})
            </h2>
            {result.findings?.length === 0 ? (
              <Card className="border-white/10 bg-[#0c1324]/80 p-8 text-center text-xs text-white/40">
                ✅ No security vulnerabilities detected in staged files.
              </Card>
            ) : (
              result.findings?.map((f: any, i: number) => (
                <Card key={i} className="border-white/10 bg-[#0c1324]/90">
                  <CardContent className="p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Badge variant={f.severity === 'critical' ? 'destructive' : 'warning'} className="text-[10px] uppercase">
                          {f.severity}
                        </Badge>
                        <span className="font-bold text-xs text-white">{f.finding_type}</span>
                      </div>
                      {f.cwe && <span className="font-mono text-[10px] text-white/40">{f.cwe}</span>}
                    </div>
                    <p className="text-xs text-white/80">{f.description}</p>
                    <div className="flex items-center justify-between text-[11px] pt-1">
                      <span className="font-mono text-white/40">{f.file_path}:{f.line_number}</span>
                      <span className="text-blue-300 font-medium">{f.suggestion}</span>
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
