import type { HTMLAttributes } from 'react';
import { cn } from '../../lib/cn';

const variants = {
  default: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300 shadow-[0_0_10px_rgba(16,185,129,0.1)]',
  secondary: 'border-blue-500/30 bg-blue-500/10 text-blue-300 shadow-[0_0_10px_rgba(59,130,246,0.1)]',
  destructive: 'border-red-500/30 bg-red-500/10 text-red-300 shadow-[0_0_10px_rgba(239,68,68,0.1)]',
  outline: 'border-white/15 bg-white/[0.03] text-white/70',
  warning: 'border-amber-500/30 bg-amber-500/10 text-amber-300 shadow-[0_0_10px_rgba(245,158,11,0.1)]',
  purple: 'border-purple-500/30 bg-purple-500/10 text-purple-300 shadow-[0_0_10px_rgba(168,85,247,0.1)]',
};

export function Badge({
  className,
  variant = 'default',
  ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: keyof typeof variants }) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide transition-colors',
        variants[variant] || variants.default,
        className,
      )}
      {...props}
    />
  );
}
