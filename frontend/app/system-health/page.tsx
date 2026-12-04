'use client';

import { useEffect, useState } from 'react';
import { getSystemHealth } from '../../lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';

export default function SystemHealthPage() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);

  async function load() {
    setLoading(true);
    try {
      const response = await getSystemHealth();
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
              📈
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              System Health & Diagnostics
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Live telemetry for FastAPI backend, SQLite database, ChromaDB vector store, and background task workers.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={load} disabled={loading} className="h-9">
          {loading ? 'Refreshing…' : '🔄 Refresh'}
        </Button>
      </div>

      {/* Core Dependencies Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {data?.dependencies?.map((dep: Record<string, any>) => {
          const isHealthy = String(dep.status).toLowerCase().includes('ok') || String(dep.status).toLowerCase().includes('healthy') || String(dep.status).toLowerCase().includes('ready');
          return (
            <Card key={String(dep.name)} className="border-white/10 bg-[#0c1324]/80">
              <CardContent className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-white/50">{String(dep.name)}</span>
                  <Badge variant={isHealthy ? 'default' : 'destructive'} className="text-[9px]">
                    {String(dep.status)}
                  </Badge>
                </div>
                <div className="flex items-center gap-2 pt-1">
                  <span className={`h-2 w-2 rounded-full ${isHealthy ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'}`} />
                  <p className="text-xs text-white/70 truncate">{String(dep.detail ?? 'Operational')}</p>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Workers & Resources Telemetry */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Workers Panel */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">Active Background Workers</CardTitle>
            <CardDescription className="text-xs">Task queue subscribers and scan processors</CardDescription>
          </CardHeader>
          <CardContent>
            {data?.workers && Object.keys(data.workers).length > 0 ? (
              <div className="space-y-2.5">
                {Object.entries(data.workers).map(([workerName, workerInfo]) => (
                  <div key={workerName} className="rounded-xl border border-white/5 bg-white/[0.02] p-3 flex items-center justify-between text-xs">
                    <div>
                      <p className="font-mono font-bold text-white">{workerName}</p>
                      <p className="text-[10px] text-white/40">{JSON.stringify(workerInfo)}</p>
                    </div>
                    <Badge variant="secondary" className="text-[10px]">Running</Badge>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-white/40">
                All background workers operational in idle-standby.
              </div>
            )}
          </CardContent>
        </Card>

        {/* Resources Panel */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">Local Host Resources</CardTitle>
            <CardDescription className="text-xs">Hardware memory and disk metrics</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(data?.resources ?? {}).map(([label, value]) => (
                <div key={label} className="rounded-xl border border-white/5 bg-white/[0.02] p-3.5">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-white/40">{label}</p>
                  <p className="mt-1 text-lg font-bold text-white font-mono">{String(value ?? '—')}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
