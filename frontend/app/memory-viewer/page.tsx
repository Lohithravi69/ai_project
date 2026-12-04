'use client';

import { useEffect, useMemo, useState } from 'react';
import { getConversationMemory } from '../../lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { useWorkspace } from '../../lib/workspace-context';

export default function MemoryViewerPage() {
  const { activeRepository } = useWorkspace();
  const [entries, setEntries] = useState<Array<Record<string, any>>>([]);
  const [selectedEntryId, setSelectedEntryId] = useState('');
  const [searchText, setSearchText] = useState('');
  const [loading, setLoading] = useState(false);

  async function loadMemory() {
    setLoading(true);
    try {
      const res = await getConversationMemory(activeRepository?.id || undefined, undefined, 100);
      setEntries(res.entries || []);
      if (res.entries?.[0]) setSelectedEntryId(res.entries[0].id);
    } catch (err) {
      console.error(err);
      setEntries([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadMemory();
  }, [activeRepository?.id]);

  const selectedEntry = entries.find((entry) => entry.id === selectedEntryId) ?? entries[0] ?? null;

  const filteredEntries = useMemo(() => {
    if (!searchText.trim()) return entries;
    const query = searchText.toLowerCase();
    return entries.filter((entry) =>
      [entry.memory_type, entry.content, entry.session_id, entry.repository_id].some((value) =>
        String(value ?? '').toLowerCase().includes(query),
      ),
    );
  }, [entries, searchText]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30 text-sm">
              🧠
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              Conversation & Long-Term Memory
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Inspect episodic and semantic session memories stored across AI pair-programming interactions.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadMemory} disabled={loading} className="h-9">
          {loading ? 'Refreshing…' : '🔄 Refresh Memory'}
        </Button>
      </div>

      {/* Search Input */}
      <Input
        value={searchText}
        onChange={(e) => setSearchText(e.target.value)}
        placeholder="Filter memory entries by concept, query, session, or memory type…"
        className="h-10 text-xs"
      />

      {/* 2-Column Inspector Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[380px_1fr]">
        {/* Left: Memory List */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-bold">Memory Index</CardTitle>
              <Badge variant="secondary" className="text-[10px]">
                {filteredEntries.length} Items
              </Badge>
            </div>
            <CardDescription className="text-xs">Select a memory block to inspect payload</CardDescription>
          </CardHeader>
          <CardContent>
            {filteredEntries.length === 0 ? (
              <div className="py-12 text-center text-xs text-white/40">
                {loading ? 'Retrieving memories…' : 'No memory records found.'}
              </div>
            ) : (
              <div className="max-h-[500px] space-y-2 overflow-y-auto pr-1">
                {filteredEntries.map((item) => {
                  const isSelected = selectedEntry?.id === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setSelectedEntryId(item.id)}
                      className={`w-full rounded-xl border p-3 text-left transition-all cursor-pointer ${
                        isSelected
                          ? 'border-blue-500/60 bg-blue-600/15 text-white ring-1 ring-blue-500/30'
                          : 'border-white/5 bg-white/[0.02] text-white/80 hover:border-white/15 hover:bg-white/[0.05]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-xs text-blue-300 font-mono">
                          {item.memory_type || 'episodic'}
                        </span>
                        <span className="text-[10px] text-white/40">
                          {item.created_at ? new Date(item.created_at).toLocaleTimeString() : 'Active'}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-white/70 line-clamp-2 leading-relaxed">
                        {item.content || JSON.stringify(item)}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Right: Selected Memory Payload */}
        <Card className="border-white/10 bg-[#0c1324]/80">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">Memory Payload & Context</CardTitle>
            <CardDescription className="text-xs">
              {selectedEntry ? `ID: ${selectedEntry.id}` : 'Select a memory from the left'}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {selectedEntry ? (
              <div className="space-y-4 text-xs">
                <div className="rounded-xl border border-white/10 bg-white/[0.02] p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-white/40 uppercase text-[10px]">Memory Type:</span>
                    <Badge variant="purple" className="text-[10px]">{selectedEntry.memory_type}</Badge>
                  </div>
                  <div>
                    <span className="text-white/40 uppercase text-[10px]">Session ID:</span>{' '}
                    <span className="font-mono text-white/70 ml-1">{selectedEntry.session_id || 'Global'}</span>
                  </div>
                  <div>
                    <span className="text-white/40 uppercase text-[10px]">Repository ID:</span>{' '}
                    <span className="font-mono text-white/70 ml-1">{selectedEntry.repository_id || 'All'}</span>
                  </div>
                </div>

                <div>
                  <div className="text-[10px] uppercase font-bold text-white/50 mb-1.5">Raw Content / Context:</div>
                  <pre className="max-h-72 overflow-y-auto rounded-xl border border-white/10 bg-black/40 p-3.5 text-xs font-mono leading-relaxed text-blue-200 whitespace-pre-wrap">
                    {selectedEntry.content || JSON.stringify(selectedEntry, null, 2)}
                  </pre>
                </div>
              </div>
            ) : (
              <div className="py-16 text-center text-xs text-white/40">
                Select a memory block on the left to inspect its detailed vector payload.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
