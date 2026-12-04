'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { v6CreateTask, v6ListTasks } from '../../lib/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { useWorkspace } from '../../lib/workspace-context';

export default function AutonomousPage() {
  const router = useRouter();
  const { activeRepository } = useWorkspace();
  const [tasks, setTasks] = useState<Record<string, any>[]>([]);
  const [objective, setObjective] = useState('');
  const [mode, setMode] = useState('full');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function loadTasks() {
    try {
      const data = await v6ListTasks();
      setTasks(data.tasks || data || []);
    } catch {
      // Ignore if offline
    }
  }

  useEffect(() => {
    void loadTasks();
  }, []);

  async function handleCreate() {
    if (!objective.trim()) return;
    setLoading(true);
    setError('');
    try {
      const task = await v6CreateTask({
        objective: objective.trim(),
        repository_id: activeRepository?.id || '',
        mode,
      });
      if (task?.id) {
        router.push(`/autonomous/${task.id}`);
      } else {
        await loadTasks();
        setObjective('');
      }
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
            🤖
          </span>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Autonomous Development Engine
          </h1>
        </div>
        <p className="mt-1 text-xs text-white/60 sm:text-sm">
          Autonomous multi-step code generation, automatic repair, and test verification agents.
        </p>
      </div>

      {/* Task Creation Card */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm font-bold">Launch Autonomous Task</CardTitle>
            {activeRepository && (
              <Badge variant="outline" className="text-[10px]">
                Target: {activeRepository.full_name}
              </Badge>
            )}
          </div>
          <CardDescription className="text-xs">Specify the autonomous goal and execution mode</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            placeholder="Autonomous Goal (e.g. Audit all SQL queries, add error boundaries, or optimize bundle size)"
            className="h-10 text-xs sm:text-sm"
          />
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <span className="text-xs text-white/50">Execution Mode:</span>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="rounded-xl border border-white/10 bg-black/40 px-3 py-1.5 text-xs text-white backdrop-blur-md focus:border-blue-500 focus:outline-none cursor-pointer"
              >
                <option value="full" className="bg-[#0c1324] text-white">Full Autonomous (Plan + Edit + Verify)</option>
                <option value="plan_only" className="bg-[#0c1324] text-white">Plan Only (Draft Steps)</option>
                <option value="safe" className="bg-[#0c1324] text-white">Safe Mode (Approval Required)</option>
              </select>
            </div>
            <Button
              onClick={handleCreate}
              disabled={loading || !objective.trim()}
              className="h-10 px-6 font-semibold"
            >
              {loading ? 'Dispatching Agent…' : 'Start Task 🚀'}
            </Button>
          </div>
          {error && (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-2 text-xs text-red-300">
              {error}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Task List */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-white uppercase tracking-wider">
            Active & Past Autonomous Tasks ({tasks.length})
          </h2>
          <Button variant="ghost" size="sm" onClick={loadTasks} className="h-7 text-xs px-2">
            🔄 Refresh
          </Button>
        </div>

        {tasks.length === 0 ? (
          <Card className="border-white/10 bg-[#0c1324]/80 p-12 text-center text-xs text-white/40">
            <p className="text-3xl mb-2">🤖</p>
            <p className="font-semibold text-white/60">No autonomous tasks dispatched yet.</p>
            <p className="mt-1">Define an objective above to trigger an autonomous engineering agent.</p>
          </Card>
        ) : (
          <div className="grid gap-3">
            {tasks.map((task) => (
              <Card
                key={task.id}
                className="border-white/10 bg-[#0c1324]/80 transition hover:border-blue-500/40 cursor-pointer"
                onClick={() => router.push(`/autonomous/${task.id}`)}
              >
                <CardContent className="p-4 flex items-center justify-between gap-4">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-xs text-white truncate">{task.objective || task.title}</span>
                      <Badge variant="outline" className="text-[9px] uppercase font-mono">
                        {task.mode || 'autonomous'}
                      </Badge>
                    </div>
                    <p className="text-[11px] text-white/40 font-mono truncate">ID: {task.id}</p>
                  </div>
                  <Badge variant="secondary" className="text-[10px] capitalize">
                    {task.status || 'Pending'}
                  </Badge>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
