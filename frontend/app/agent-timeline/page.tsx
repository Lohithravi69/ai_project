'use client';

import { useEffect, useState } from 'react';
import { getAgentObservability } from '../../lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';

export default function AgentTimelinePage() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);

  async function load() {
    setLoading(true);
    try {
      const response = await getAgentObservability();
      setData(response);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30 text-sm">
              ⏱️
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              Agent Execution Timeline & Observability
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Live execution traces, autonomous subagent lifecycles, and tool invocation history.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={load} disabled={loading} className="h-9">
          {loading ? 'Refreshing…' : '🔄 Refresh Timeline'}
        </Button>
      </div>

      {/* Vitals */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
          <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Active Agents</p>
          <p className="mt-1 text-2xl font-bold text-emerald-400 font-mono">
            {data?.executions?.filter((e: any) => e.status === 'running').length || 0}
          </p>
          <Badge variant="default" className="mt-2 text-[9px]">Standby / Ready</Badge>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
          <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Total Executions</p>
          <p className="mt-1 text-2xl font-bold text-white font-mono">{data?.executions?.length || 0}</p>
          <Badge variant="secondary" className="mt-2 text-[9px]">Recorded</Badge>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#0c1324]/80 p-4 text-center">
          <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">Queue Depth</p>
          <p className="mt-1 text-2xl font-bold text-blue-400 font-mono">
            {Object.keys(data?.task_queue ?? {}).length || 0}
          </p>
          <Badge variant="secondary" className="mt-2 text-[9px]">0 Pending</Badge>
        </div>
      </div>

      {/* Timeline Stream */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-bold">Execution History Stream</CardTitle>
          <CardDescription className="text-xs">Chronological trace of agent invocations</CardDescription>
        </CardHeader>
        <CardContent>
          {data?.executions && data.executions.length > 0 ? (
            <div className="space-y-3 max-h-[480px] overflow-y-auto pr-1">
              {data.executions.map((execution: Record<string, any>) => (
                <div
                  key={execution.id}
                  className="rounded-xl border border-white/5 bg-white/[0.02] p-4 space-y-2 transition hover:border-blue-500/30"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-xs text-white">
                        {execution.agent_name || 'Agent'} / {execution.task_name || 'Task'}
                      </span>
                      <Badge variant="outline" className="text-[9px] uppercase font-mono">
                        {execution.status || 'completed'}
                      </Badge>
                    </div>
                    <span className="text-[10px] text-white/40 font-mono">
                      {execution.created_at ? new Date(execution.created_at).toLocaleTimeString() : 'Recent'}
                    </span>
                  </div>
                  <p className="text-xs text-white/70">
                    Repository: <span className="text-blue-300 font-mono">{execution.repository_id || 'Active Workspace'}</span>
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <div className="py-12 text-center text-xs text-white/40">
              No recent background agent executions recorded.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
