'use client';

import { useState } from 'react';
import { ragChat } from '../../lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card';
import { Textarea } from '../../components/ui/textarea';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { MessageSquareCode } from 'lucide-react';
import { HologramIcon } from '../../components/ui/hologram-icon';
import { useWorkspace } from '../../lib/workspace-context';

const SAMPLE_QUESTIONS = [
  'How does the AST parser work and what symbols does it index?',
  'Explain the WebAuthn passkey authentication lifecycle',
  'What background tasks and worker threads run asynchronously?',
  'Where are the ChromaDB collection embeddings generated?',
];

export default function RagChatPage() {
  const { repositories, activeRepositoryId, setActiveRepositoryId, activeRepository } = useWorkspace();
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState<string | null>(null);
  const [sources, setSources] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(false);

  async function handleSend(customQuery?: string) {
    const q = customQuery || query;
    if (!q.trim()) return;
    setLoading(true);
    setAnswer(null);
    setSources([]);
    try {
      const res = await ragChat(q, activeRepositoryId || undefined);
      setAnswer(res.answer);
      setSources(res.sources ?? []);
    } catch (err: any) {
      setAnswer(`Error: ${err?.message ?? String(err)}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header & Repo Picker */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <HologramIcon icon={MessageSquareCode} variant="blue" size="md" />
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              RAG Architecture Copilot
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Ground architectural questions in your local vector embeddings and AST code symbols.
          </p>
        </div>

        {/* Workspace Switcher */}
        {repositories.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={activeRepositoryId}
              onChange={(e) => setActiveRepositoryId(e.target.value)}
              className="rounded-xl border border-white/15 bg-black/40 px-3 py-1.5 text-xs text-white backdrop-blur-md focus:border-blue-500 focus:outline-none cursor-pointer"
            >
              {repositories.map((repo) => (
                <option key={repo.id} value={repo.id} className="bg-[#0c1324] text-white">
                  {repo.full_name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Query Formulation Card */}
      <Card className="border-white/10 bg-[#0c1324]/80">
        <CardContent className="pt-5 space-y-3">
          <Textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={
              activeRepository
                ? `Ask any technical question about ${activeRepository.full_name}…`
                : 'Ask a question about your software architecture…'
            }
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                void handleSend();
              }
            }}
            className="min-h-[100px] text-xs sm:text-sm"
          />

          {/* Suggested Questions */}
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] text-white/40 mr-1">Suggested:</span>
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => {
                  setQuery(q);
                  void handleSend(q);
                }}
                className="rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1 text-[11px] text-white/70 hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300 transition cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          <div className="flex justify-end pt-1">
            <Button
              onClick={() => void handleSend()}
              disabled={loading || !query.trim()}
              className="h-10 px-6 font-semibold"
            >
              {loading ? 'Synthesizing Architecture…' : 'Query Copilot ↵'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Copilot Answer & Citation Sources */}
      {answer && (
        <Card className="border-white/10 bg-[#0c1324]/90 shadow-xl">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-bold">Copilot Explanation</CardTitle>
              <button
                type="button"
                onClick={() => void navigator.clipboard.writeText(answer)}
                className="text-xs text-white/40 hover:text-blue-400 transition"
              >
                Copy Answer
              </button>
            </div>
            <CardDescription className="text-xs">
              Grounded using ChromaDB vector retrieval and local repository symbols
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-xl border border-white/5 bg-black/40 p-4 text-xs sm:text-sm leading-relaxed text-white/90 whitespace-pre-wrap font-sans">
              {answer}
            </div>

            {/* Citations & Source Evidence */}
            {sources.length > 0 && (
              <div className="space-y-2 pt-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-white/50">
                  Retrieved Code Sources ({sources.length})
                </h3>
                <div className="grid gap-2 sm:grid-cols-2">
                  {sources.map((src, i) => (
                    <div
                      key={i}
                      className="rounded-xl border border-white/10 bg-white/[0.02] p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-blue-300 font-semibold truncate max-w-[200px]">
                          {String(src.path || src.file_path || `Source #${i + 1}`)}
                        </span>
                        <Badge variant="outline" className="text-[9px]">
                          Score: {String(src.score ?? '—')}
                        </Badge>
                      </div>
                      {src.content ? (
                        <p className="text-[11px] text-white/60 line-clamp-2 font-mono">
                          {String(src.content)}
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
