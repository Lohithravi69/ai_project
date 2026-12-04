'use client';

import { useEffect, useState } from 'react';
import { v4ListApprovalRequests, v4ApproveRequest, v4RejectRequest } from '../../lib/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Badge } from '../../components/ui/badge';

export default function ApprovalCenterPage() {
  const [requests, setRequests] = useState<Array<Record<string, any>>>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    try {
      const data = await v4ListApprovalRequests();
      setRequests(data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleApprove(id: string) {
    setActionLoading(id);
    try {
      await v4ApproveRequest(id);
      await load();
    } catch (err) {
      console.error(err);
    } finally {
      setActionLoading(null);
    }
  }

  async function handleReject(id: string) {
    const reason = prompt('Rejection reason (optional):');
    setActionLoading(id);
    try {
      await v4RejectRequest(id, reason || '');
      await load();
    } catch (err) {
      console.error(err);
    } finally {
      setActionLoading(null);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30 text-sm">
              🛡️
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              Human-in-the-Loop Approval Center
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Review and grant permission for sensitive local file edits, system commands, and deployment scripts.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={load} disabled={loading} className="h-9">
          {loading ? 'Refreshing…' : '🔄 Refresh'}
        </Button>
      </div>

      {/* Requests List */}
      {loading ? (
        <div className="py-12 text-center text-xs text-white/40">Loading approval requests…</div>
      ) : requests.length === 0 ? (
        <Card className="border-white/10 bg-[#0c1324]/80 p-12 text-center text-xs text-white/40">
          <p className="text-3xl mb-2">✅</p>
          <p className="font-semibold text-white/70">No pending approval requests</p>
          <p className="mt-1">All autonomous operations are verified or running within safe boundaries.</p>
        </Card>
      ) : (
        <div className="space-y-4">
          {requests.map((req) => (
            <Card key={req.id} className="border-white/10 bg-[#0c1324]/90 shadow-lg">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <CardTitle className="text-sm font-bold font-mono text-blue-300">Request #{req.id}</CardTitle>
                    <Badge variant="warning" className="text-[10px]">
                      {req.status || 'Pending Review'}
                    </Badge>
                  </div>
                  <span className="text-[10px] text-white/40 font-mono">
                    {req.created_at ? new Date(req.created_at).toLocaleString() : 'Recent'}
                  </span>
                </div>
                <CardDescription className="text-xs">{req.action_type || 'File Modification Request'}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="rounded-xl border border-white/5 bg-black/40 p-3.5 text-xs font-mono text-white/80 space-y-1.5">
                  <div>
                    <span className="text-white/40 uppercase text-[10px]">Target File / Action:</span>{' '}
                    <span className="text-emerald-300 font-bold">{req.target || req.file_path || 'Repository Scope'}</span>
                  </div>
                  {req.diff && (
                    <pre className="max-h-40 overflow-y-auto pt-2 text-[11px] text-blue-200">
                      {req.diff}
                    </pre>
                  )}
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={actionLoading === req.id}
                    onClick={() => void handleReject(req.id)}
                    className="h-9 px-4 text-xs text-red-400 hover:bg-red-500/10 hover:text-red-300"
                  >
                    Reject
                  </Button>
                  <Button
                    size="sm"
                    disabled={actionLoading === req.id}
                    onClick={() => void handleApprove(req.id)}
                    className="h-9 px-5 text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white"
                  >
                    {actionLoading === req.id ? 'Approving…' : '✓ Approve & Execute'}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
