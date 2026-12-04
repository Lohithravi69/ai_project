'use client';

import { useEffect, useState } from 'react';

import { applyFileFix, fetchFileContent, suggestFileFix } from '../lib/api';
import type { FileSummary } from '../lib/types';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Textarea } from './ui/textarea';

type Props = {
  repositoryId: string;
  file: FileSummary;
  onClose: () => void;
  onApplied: () => void;
};

export function FileViewer({ repositoryId, file, onClose, onApplied }: Props) {
  const [content, setContent] = useState('');
  const [editable, setEditable] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [instruction, setInstruction] = useState('Fix bugs and improve the code while preserving its purpose.');
  const [suggesting, setSuggesting] = useState(false);
  const [showSuggestion, setShowSuggestion] = useState(false);
  const [applying, setApplying] = useState(false);
  const [status, setStatus] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    setShowSuggestion(false);
    setStatus('');
    fetchFileContent(repositoryId, file.path)
      .then((data) => {
        if (cancelled) return;
        setContent(data.content);
        setEditable(data.content);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : 'Failed to load file');
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [repositoryId, file.path]);

  async function handleSuggest() {
    if (!instruction.trim()) return;
    setSuggesting(true);
    setError('');
    setStatus('');
    try {
      const result = await suggestFileFix(repositoryId, file.path, instruction);
      setEditable(result.suggested_content);
      setShowSuggestion(true);
      setStatus('AI fix suggestion ready — review below, then Apply fix.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI fix failed');
    } finally {
      setSuggesting(false);
    }
  }

  async function handleApply() {
    setApplying(true);
    setError('');
    setStatus('');
    try {
      const result = await applyFileFix(repositoryId, file.path, editable);
      setContent(editable);
      setShowSuggestion(false);
      setStatus(`Applied — repository re-scanned (${result.rescan_status}).`);
      onApplied();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Apply failed');
    } finally {
      setApplying(false);
    }
  }

  return (
    <Card className="bg-white/[0.04]">
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <CardTitle className="truncate">{file.path}</CardTitle>
            <div className="mt-2 flex items-center gap-2">
              <Badge>{file.language}</Badge>
              {loading ? <span className="text-xs text-white/40">Loading…</span> : null}
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={onClose}>Back</Button>
        </div>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          <Textarea
            className="min-h-[220px] font-mono text-xs"
            value={editable}
            onChange={(e) => {
              setEditable(e.currentTarget.value);
              setShowSuggestion(false);
            }}
            disabled={loading}
            spellCheck={false}
          />
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" disabled={loading || suggesting || !instruction.trim()} onClick={() => void handleSuggest()}>
              {suggesting ? 'Suggesting…' : 'Suggest AI fix'}
            </Button>
            <Button size="sm" disabled={loading || applying || editable === content} onClick={() => void handleApply()}>
              {applying ? 'Applying…' : 'Apply fix'}
            </Button>
            {showSuggestion ? <span className="self-center text-xs text-yellow-300/80">Edits pending — review then apply.</span> : null}
          </div>
          <div>
            <p className="label mb-1">Fix instruction</p>
            <Textarea
              className="min-h-[56px] text-sm"
              value={instruction}
              onChange={(e) => setInstruction(e.currentTarget.value)}
              disabled={suggesting}
              placeholder="Describe the fix you want, e.g. handle the division-by-zero edge case."
            />
          </div>
          {status ? <p className="text-xs text-green-400">{status}</p> : null}
          {error ? <p className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">{error}</p> : null}
        </div>
      </CardContent>
    </Card>
  );
}
