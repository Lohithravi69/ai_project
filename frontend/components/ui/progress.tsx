import type { HTMLAttributes } from 'react';
import { cn } from '../../lib/cn';

export function Progress({ value = 0, className, ...props }: HTMLAttributes<HTMLDivElement> & { value?: number }) {
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className={cn('h-2 overflow-hidden rounded-full bg-white/[0.08] shadow-inner', className)} {...props}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-blue-500 via-indigo-500 to-emerald-400 transition-all duration-300 shadow-[0_0_12px_rgba(59,130,246,0.5)]"
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
