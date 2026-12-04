'use client';

import { useEffect, useState } from 'react';

import { deployRepository, fixAndRedeploy, listDeployments, stopDeployment, verifyDeployment } from '../lib/api';
import type { Deployment } from '../lib/types';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';

type Props = {
  repositoryId: string;
  repositoryName: string;
};

function statusVariant(status: string) {
  if (status === 'running') return 'default' as const;
  if (status === 'error') return 'destructive' as const;
  if (status === 'verifying') return 'secondary' as const;
  return 'outline' as const;
}

export function DeployPanel({ repositoryId, repositoryName }: Props) {
  const [deployment, setDeployment] = useState<Deployment | null>(null);
  const [busy, setBusy] = useState(false);
  const [verify, setVerify] = useState<string>('');
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    void listDeployments()
      .then((all) => {
        if (cancelled) return;
        const found = all.find((d) => d.repository_id === repositoryId);
        if (found) setDeployment(found);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [repositoryId]);

  async function handleDeploy() {
    setBusy(true);
    setError('');
    setVerify('');
    try {
      const result = await deployRepository(repositoryId);
      setDeployment(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Deploy failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleStop() {
    setBusy(true);
    setError('');
    setVerify('');
    try {
      const result = await stopDeployment(repositoryId);
      setDeployment(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Stop failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleVerify() {
    setBusy(true);
    setError('');
    try {
      const result = await verifyDeployment(repositoryId);
      setVerify(`${result.healthy ? 'Healthy' : 'Unhealthy'} — ${result.detail}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verify failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleFix() {
    setBusy(true);
    setError('');
    setVerify('');
    try {
      const result = await fixAndRedeploy(repositoryId);
      if (result.deployment) {
        setDeployment(result.deployment);
        setVerify(result.deployment.status === 'running' ? `Deployed after fixing ${result.applied_fixes.length} issue(s).` : result.deployment.message);
      } else {
        setError(result.message || 'Fixes not applied');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Auto-fix failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="bg-white/[0.04]">
      <CardHeader>
        <div>
          <CardTitle>Local Preview / Deploy</CardTitle>
          <div className="mt-2 flex items-center gap-2">
            <Badge variant={statusVariant(deployment?.status ?? 'stopped')}>{deployment?.status ?? 'stopped'}</Badge>
            <Badge>{deployment?.project_type ?? 'not detected'}</Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="space-y-3 text-sm text-white/70">
          {deployment?.url ? (
            <div className="rounded-3xl border border-white/10 bg-black/20 p-4">
              <p className="label mb-1">Preview URL</p>
              <a href={deployment.url} target="_blank" rel="noreferrer" className="break-all text-blue-300 underline">{deployment.url}</a>
              <p className="mt-1 text-xs text-white/50">{deployment.message}</p>
            </div>
          ) : (
            <p className="rounded-3xl border border-dashed border-white/10 bg-white/[0.03] p-4 text-xs text-white/50">
              Deploy {repositoryName} to a local preview server. Pre-deploy checks run first; on failure you can auto-fix and redeploy.
            </p>
          )}

          {deployment && deployment.checks.length > 0 ? (
            <div className="rounded-3xl border border-white/10 bg-black/20 p-4">
              <p className="label mb-2">Pre-deploy checks</p>
              <div className="space-y-2">
                {deployment.checks.map((check) => (
                  <div key={check.name} className="flex items-start justify-between gap-2 text-xs">
                    <span className="text-white/70">{check.name}</span>
                    <span className={check.status === 'ok' ? 'text-green-400' : 'text-red-400'}>
                      {check.status}{check.detail ? ` — ${check.detail}` : ''}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy || !repositoryId} onClick={() => void handleDeploy()}>
              {busy ? 'Working…' : 'Deploy'}
            </Button>
            <Button size="sm" variant="secondary" disabled={busy || !repositoryId} onClick={() => void handleVerify()}>
              Verify
            </Button>
            <Button size="sm" variant="destructive" disabled={busy || !repositoryId} onClick={() => void handleStop()}>
              Stop
            </Button>
            <Button size="sm" variant="outline" disabled={busy || !repositoryId} onClick={() => void handleFix()}>
              Auto-fix & redeploy
            </Button>
          </div>

          {verify ? <p className="text-xs text-green-400">{verify}</p> : null}
          {error ? <p className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">{error}</p> : null}
        </div>
      </CardContent>
    </Card>
  );
}
