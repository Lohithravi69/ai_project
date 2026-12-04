'use client';

import { useState } from 'react';
import { v4CreatePlan } from '../../lib/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Badge } from '../../components/ui/badge';
import { useWorkspace } from '../../lib/workspace-context';

export default function ExecutionPlannerPage() {
  const { activeRepository } = useWorkspace();
  const [objective, setObjective] = useState('');
  const [requestText, setRequestText] = useState('');
  const [files, setFiles] = useState('');
  const [plan, setPlan] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleCreate() {
    if (!objective.trim() || !requestText.trim()) return;
    setLoading(true);
    setError('');
    try {
      const result = await v4CreatePlan({
        objective: objective.trim(),
        request_text: requestText.trim(),
        repository_ids: activeRepository ? [activeRepository.id] : [],
        affected_files: files ? files.split(',').map((s) => s.trim()) : [],
      });
      setPlan(result);
    } catch (err) {
      setError(String(err));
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
            ⚡
          </span>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Autonomous Execution Planner
          </h1>
        </div>
        <p className="mt-1 text-xs text-white/60 sm:text-sm">
          Translate high-level engineering objectives into structured, dependency-ordered execution steps.
        </p>
      </div>

      {/* Plan Creation Form */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm font-bold">New Execution Plan</CardTitle>
            {activeRepository && (
              <Badge variant="outline" className="text-[10px] font-mono">
                Target: {activeRepository.full_name}
              </Badge>
            )}
          </div>
          <CardDescription className="text-xs">Specify the target objective and execution context</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            placeholder="Objective (e.g., Implement biometric authentication fallback or refactor AST scanner)"
            className="h-10 text-xs sm:text-sm"
          />
          <Textarea
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            placeholder="Describe the exact requirements, technical constraints, and desired behavior..."
            className="min-h-[110px] text-xs sm:text-sm"
          />
          <Input
            value={files}
            onChange={(e) => setFiles(e.target.value)}
            placeholder="Affected files (comma-separated, e.g. frontend/lib/auth.ts, backend/security/passkeys.py)"
            className="h-10 text-xs sm:text-sm font-mono"
          />
          <div className="flex justify-end pt-1">
            <Button
              onClick={handleCreate}
              disabled={loading || !objective.trim() || !requestText.trim()}
              className="h-10 px-6 font-semibold"
            >
              {loading ? 'Synthesizing Plan…' : 'Generate Execution Plan ↵'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-xs text-red-300">
          ⚠️ {error}
        </div>
      )}

      {/* Plan Results Display */}
      {plan && (
        <Card className="border-white/10 bg-[#0c1324]/90 shadow-xl">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-sm font-bold">Plan #{plan.id || 'Active'}</CardTitle>
                <CardDescription className="text-xs">{plan.objective || objective}</CardDescription>
              </div>
              <Badge variant="secondary" className="text-[10px]">
                {plan.status || 'Ready for Execution'}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {plan.steps && Array.isArray(plan.steps) && plan.steps.length > 0 ? (
              <div className="space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider text-white/50">Execution Steps</h3>
                {plan.steps.map((step: any, idx: number) => (
                  <div
                    key={idx}
                    className="flex items-start gap-3 rounded-xl border border-white/5 bg-white/[0.02] p-3.5 text-xs"
                  >
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-blue-600/20 text-[11px] font-bold text-blue-300 border border-blue-500/30">
                      {idx + 1}
                    </span>
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className="font-semibold text-white">{step.description || step.title || step.action}</p>
                      {step.tool && (
                        <span className="rounded bg-black/40 px-1.5 py-0.5 font-mono text-[10px] text-blue-300">
                          tool: {step.tool}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="rounded-xl border border-white/5 bg-black/30 p-3.5">
              <pre className="max-h-60 overflow-y-auto text-xs font-mono text-slate-300">
                {JSON.stringify(plan, null, 2)}
              </pre>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
