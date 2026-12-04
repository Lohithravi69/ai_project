'use client';

import { useState } from 'react';
import { semanticSearch } from '../../lib/api';
import type { SearchResult } from '../../lib/types';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { FileSearch } from 'lucide-react';
import { HologramIcon } from '../../components/ui/hologram-icon';
import { useWorkspace } from '../../lib/workspace-context';

const QUICK_QUERIES = [
  'WebAuthn passkeys and biometric authentication',
  'AST symbol parser and dependency graph',
  'ChromaDB vector embedding pipeline',
  'FastAPI router endpoints and authentication gates',
  'Autonomous execution planner and task runner',
];

export default function SemanticSearchPage() {
  const { activeRepository } = useWorkspace();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  async function handleSearch(customQuery?: string) {
    const q = customQuery || query;
    if (!q.trim()) return;
    setLoading(true);
    setSearched(true);
    try {
      const res = await semanticSearch(q);
      setResults(res.results || []);
    } catch (err) {
      console.error(err);
      setResults([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2.5">
          <HologramIcon icon={FileSearch} variant="indigo" size="md" />
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Semantic Vector Code Search
          </h1>
        </div>
        <p className="mt-1 text-xs text-white/60 sm:text-sm">
          Natural language code search powered by ChromaDB embeddings. Finds relevant functions, classes, and logic across the entire codebase.
        </p>
      </div>

      {/* Search Bar & Quick Prompts */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardContent className="pt-5 space-y-4">
          <div className="flex gap-2">
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                activeRepository
                  ? `Search ${activeRepository.full_name} code with natural language…`
                  : 'Search indexed codebase by concept or logic…'
              }
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleSearch();
              }}
              className="h-11 text-xs sm:text-sm"
              autoFocus
            />
            <Button
              onClick={() => void handleSearch()}
              disabled={loading || !query.trim()}
              className="h-11 px-6 font-semibold"
            >
              {loading ? 'Searching Vectors…' : 'Search Code'}
            </Button>
          </div>

          {/* Quick Query Suggestions */}
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <span className="text-[11px] text-white/40 mr-1">Suggested:</span>
            {QUICK_QUERIES.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => {
                  setQuery(item);
                  void handleSearch(item);
                }}
                className="rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1 text-[11px] text-white/70 hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300 transition cursor-pointer"
              >
                {item}
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Search Results */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-white uppercase tracking-wider">
            {searched ? `Found ${results.length} Code Matches` : 'Recent Semantic Indexes'}
          </h2>
          {results.length > 0 && (
            <Badge variant="secondary" className="text-[10px]">
              ChromaDB Ranker
            </Badge>
          )}
        </div>

        {results.length === 0 ? (
          <Card className="border-white/10 bg-[#0c1324]/80 p-12 text-center text-xs text-white/40">
            {searched ? (
              <div>
                <p className="text-3xl mb-2">🔍</p>
                <p className="font-semibold text-white/60">No exact semantic matches found.</p>
                <p className="mt-1">Try querying general architectural concepts or scan your repository first.</p>
              </div>
            ) : (
              <div>
                <p className="text-3xl mb-2">💡</p>
                <p className="font-semibold text-white/60">Search with natural language concepts</p>
                <p className="mt-1">Type in what code does, and the vector store will surface the exact files.</p>
              </div>
            )}
          </Card>
        ) : (
          <div className="grid gap-4">
            {results.map((r, idx) => {
              const relevancePercent = Math.round(Math.max(0, Math.min(100, (1 - (r.score || 0)) * 100)));
              return (
                <Card key={r.id || idx} className="border-white/10 bg-[#0c1324]/80 transition hover:border-blue-500/40">
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-blue-300">{r.id || `Result #${idx + 1}`}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={relevancePercent > 70 ? 'default' : 'secondary'}
                          className="text-[10px]"
                        >
                          {relevancePercent}% Relevance
                        </Badge>
                        <button
                          type="button"
                          onClick={() => void navigator.clipboard.writeText(r.content)}
                          className="text-[11px] text-white/40 hover:text-white transition cursor-pointer"
                        >
                          Copy
                        </button>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <pre className="max-h-72 overflow-x-auto rounded-xl border border-white/5 bg-black/40 p-3.5 text-xs font-mono leading-relaxed text-slate-200">
                      {r.content}
                    </pre>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
