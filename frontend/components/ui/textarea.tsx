import type { TextareaHTMLAttributes } from 'react';
import { cn } from '../../lib/cn';

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        'min-h-[100px] w-full rounded-xl border border-white/10 bg-white/[0.04] p-3.5 text-sm text-white placeholder:text-white/35 transition-all duration-150 focus:border-blue-500/80 focus:bg-white/[0.07] focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:cursor-not-allowed disabled:opacity-50 resize-y font-sans',
        className,
      )}
      {...props}
    />
  );
}
