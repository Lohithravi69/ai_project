'use client';

import { useMemo, useState, useEffect } from 'react';
import { projectGraph, fetchRepositories } from '../../lib/api';
import type { Repository } from '../../lib/types';
import { GraphSphere3D } from '../../components/3d/graph-sphere-3d';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import { Network } from 'lucide-react';
import { HologramIcon } from '../../components/ui/hologram-icon';

export default function ProjectGraphPage() {
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [repositoryId, setRepositoryId] = useState('');
  const [nodes, setNodes] = useState<Array<Record<string, any>>>([]);
  const [edges, setEdges] = useState<Array<Record<string, any>>>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string>('');
  const [filterText, setFilterText] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchRepositories().then((repos) => {
      setRepositories(repos);
      if (repos[0]) {
        setRepositoryId(repos[0].id);
        void loadGraphForRepo(repos[0].id);
      }
    }).catch(() => null);
  }, []);

  const selectedNode = nodes.find((node) => node.node_id === selectedNodeId) ?? null;

  const filteredNodes = useMemo(() => {
    if (!filterText.trim()) return nodes;
    const query = filterText.toLowerCase();
    return nodes.filter((node) =>
      [node.name, node.node_type, node.canonical_path].some((value) =>
        String(value ?? '').toLowerCase().includes(query),
      ),
    );
  }, [filterText, nodes]);

  const filteredEdges = useMemo(() => {
    if (!selectedNodeId) return edges;
    return edges.filter((edge) => edge.from_node === selectedNodeId || edge.to_node === selectedNodeId);
  }, [edges, selectedNodeId]);

  async function loadGraphForRepo(repoId: string) {
    if (!repoId) return;
    setLoading(true);
    try {
      const res = await projectGraph(repoId);
      setNodes(res.nodes || []);
      setEdges(res.edges || []);
      if (res.nodes?.[0]) {
        setSelectedNodeId(res.nodes[0].node_id);
      }
    } catch (err) {
      console.error(err);
      setNodes([]);
      setEdges([]);
    } finally {
      setLoading(false);
    }
  }

  const selectedRepo = repositories.find((r) => r.id === repositoryId);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <HologramIcon icon={Network} variant="cyan" size="md" />
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              3D Neural Project Graph
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Interactive AST dependency network, function callers, and structural symbol relationships in 3D.
          </p>
        </div>

        {/* Repository Switcher */}
        {repositories.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={repositoryId}
              onChange={(e) => {
                setRepositoryId(e.target.value);
                void loadGraphForRepo(e.target.value);
              }}
              className="rounded-xl border border-white/15 bg-black/40 px-3 py-1.5 text-xs text-white backdrop-blur-md focus:border-blue-500 focus:outline-none"
            >
              {repositories.map((repo) => (
                <option key={repo.id} value={repo.id} className="bg-[#0c1324] text-white">
                  {repo.full_name}
                </option>
              ))}
            </select>
            <Button
              variant="secondary"
              size="sm"
              disabled={loading || !repositoryId}
              onClick={() => void loadGraphForRepo(repositoryId)}
            >
              {loading ? 'Refreshing…' : 'Refresh'}
            </Button>
          </div>
        )}
      </div>

      {/* 3D Graph Sphere Viewport */}
      <GraphSphere3D
        repositoryName={selectedRepo?.full_name || 'Code Topology Sphere'}
        nodeCount={Math.min(90, Math.max(30, nodes.length || 50))}
      />

      {/* Search & Filter Bar */}
      <div className="flex gap-3">
        <Input
          value={filterText}
          onChange={(e) => setFilterText(e.target.value)}
          placeholder="Filter nodes by symbol name, class, function, or file path…"
          className="h-10 text-xs"
        />
      </div>

      {/* Node Inspector Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Nodes List Card */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm">AST Symbols</CardTitle>
              <Badge variant="secondary" className="text-[10px]">
                {filteredNodes.length} Nodes
              </Badge>
            </div>
            <CardDescription>Click a symbol to inspect its call graph</CardDescription>
          </CardHeader>
          <CardContent>
            {filteredNodes.length === 0 ? (
              <div className="py-8 text-center text-xs text-white/40">
                {loading ? 'Loading graph symbols…' : 'No symbols found for this query.'}
              </div>
            ) : (
              <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
                {filteredNodes.map((n) => {
                  const isSelected = selectedNodeId === n.node_id;
                  return (
                    <button
                      key={n.node_id}
                      onClick={() => setSelectedNodeId(n.node_id)}
                      className={`w-full rounded-xl border p-2.5 text-left transition-all cursor-pointer ${
                        isSelected
                          ? 'border-blue-500/60 bg-blue-600/15 text-white ring-1 ring-blue-500/30'
                          : 'border-white/5 bg-white/[0.02] text-white/80 hover:border-white/15 hover:bg-white/[0.05]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-xs text-blue-300 truncate">{n.name}</span>
                        <Badge variant="outline" className="text-[9px] uppercase">
                          {n.node_type || 'symbol'}
                        </Badge>
                      </div>
                      <div className="mt-0.5 text-[10px] text-white/40 truncate">{n.canonical_path}</div>
                    </button>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Selected Symbol Metadata Card */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader>
            <CardTitle className="text-sm">Symbol Details</CardTitle>
            <CardDescription>Inspecting active AST node metadata</CardDescription>
          </CardHeader>
          <CardContent>
            {selectedNode ? (
              <div className="space-y-3 text-xs">
                <div className="rounded-xl border border-white/10 bg-white/[0.02] p-3 space-y-1.5">
                  <div>
                    <span className="text-white/40 uppercase text-[10px]">Symbol Name:</span>{' '}
                    <span className="font-bold text-white font-mono">{selectedNode.name}</span>
                  </div>
                  <div>
                    <span className="text-white/40 uppercase text-[10px]">Node Type:</span>{' '}
                    <Badge variant="secondary" className="text-[10px] ml-1">{selectedNode.node_type}</Badge>
                  </div>
                  <div className="truncate">
                    <span className="text-white/40 uppercase text-[10px]">Path:</span>{' '}
                    <span className="text-white/70 font-mono text-[11px]">{selectedNode.canonical_path}</span>
                  </div>
                </div>

                <div>
                  <div className="text-[10px] uppercase font-semibold text-white/50 mb-1">AST Metadata:</div>
                  <pre className="max-h-56 overflow-auto rounded-xl border border-white/10 bg-black/40 p-3 text-[11px] font-mono leading-relaxed text-blue-200">
                    {JSON.stringify(selectedNode.metadata_json ?? {}, null, 2)}
                  </pre>
                </div>
              </div>
            ) : (
              <div className="py-12 text-center text-xs text-white/40">
                Select a symbol node from the left column to inspect its AST metadata.
              </div>
            )}
          </CardContent>
        </Card>

        {/* Related Edges / Callers Card */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm">Call Graph Edges</CardTitle>
              <Badge variant="outline" className="text-[10px]">
                {filteredEdges.length} Links
              </Badge>
            </div>
            <CardDescription>Incoming and outgoing call connections</CardDescription>
          </CardHeader>
          <CardContent>
            {filteredEdges.length === 0 ? (
              <div className="py-12 text-center text-xs text-white/40">
                No active edge connections for this node.
              </div>
            ) : (
              <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
                {filteredEdges.map((e, idx) => (
                  <div
                    key={e.edge_id || idx}
                    className="rounded-xl border border-white/5 bg-white/[0.02] p-2.5 text-xs text-white/80 space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <Badge variant="purple" className="text-[9px]">
                        {e.edge_type || 'calls'}
                      </Badge>
                    </div>
                    <div className="text-[11px] font-mono text-white/70 truncate">
                      <span className="text-blue-400">{e.from_node}</span> → <span className="text-emerald-400">{e.to_node}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
