import type { ButtonHTMLAttributes } from 'react';
import { cn } from '../../lib/cn';

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'outline' | 'destructive' | 'glow';
  size?: 'sm' | 'md' | 'lg';
};

export function Button({ className, variant = 'primary', size = 'md', ...props }: ButtonProps) {
  const variants: Record<string, string> = {
    primary:
      'bg-gradient-to-r from-blue-600 to-indigo-600 text-white font-semibold shadow-lg shadow-blue-500/20 hover:from-blue-500 hover:to-indigo-500 hover:shadow-blue-500/30 active:scale-[0.98]',
    glow:
      'bg-blue-600 text-white font-semibold shadow-[0_0_20px_rgba(59,130,246,0.5)] hover:bg-blue-500 hover:shadow-[0_0_25px_rgba(59,130,246,0.7)] active:scale-[0.98]',
    secondary:
      'bg-white/[0.06] text-white/90 border border-white/10 hover:bg-white/[0.12] hover:border-white/20 active:scale-[0.98]',
    ghost:
      'bg-transparent text-white/70 hover:bg-white/[0.08] hover:text-white',
    outline:
      'border border-white/15 bg-black/20 text-white/80 hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300 active:scale-[0.98]',
    destructive:
      'bg-red-500/10 text-red-300 border border-red-500/30 hover:bg-red-500/20 active:scale-[0.98]',
  };

  const sizes: Record<string, string> = {
    sm: 'px-3 py-1.5 text-xs rounded-lg',
    md: 'px-4 py-2 text-sm rounded-xl',
    lg: 'px-5 py-2.5 text-base rounded-xl',
  };

  return (
    <button
      className={cn(
        'inline-flex items-center justify-center font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-50 select-none cursor-pointer',
        variants[variant] || variants.primary,
        sizes[size] || sizes.md,
        className,
      )}
      {...props}
    />
  );
}
