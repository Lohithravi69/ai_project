import { backendUrl } from './api';
import { getAccessToken } from './auth';

export type TaskEvent = {
  topic: string;
  event: string;
  status: string;
  repository_id?: string | null;
  repository_name?: string | null;
  task_id?: string | null;
  message?: string;
  timestamp: number;
};

export function subscribeTaskEvents(onEvent: (event: TaskEvent) => void): () => void {
  let cancelled = false;
  let controller: AbortController | null = null;

  async function connect() {
    const token = getAccessToken();
    controller = new AbortController();
    try {
      const response = await fetch(`${backendUrl}/api/tasks/stream`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: controller.signal,
        cache: 'no-store',
      });
      if (!response.ok || !response.body) return;
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (!cancelled) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() ?? '';
        for (const part of parts) {
          const dataLine = part.split('\n').find((line) => line.startsWith('data: '));
          if (!dataLine) continue;
          try {
            onEvent(JSON.parse(dataLine.slice(6)) as TaskEvent);
          } catch {
            // Ignore malformed frames.
          }
        }
      }
    } catch {
      // Connection closed or aborted.
    }
  }

  void connect();

  return () => {
    cancelled = true;
    controller?.abort();
  };
}
