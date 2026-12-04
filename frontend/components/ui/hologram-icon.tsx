'use client';

import React from 'react';
import { LucideIcon } from 'lucide-react';

interface HologramIconProps {
  icon: LucideIcon;
  variant?: 'blue' | 'indigo' | 'cyan' | 'purple' | 'emerald' | 'amber' | 'red';
  size?: 'sm' | 'md' | 'lg' | 'xl';
  className?: string;
  glow?: boolean;
}

const VARIANTS = {
  blue: {
    bg: 'from-blue-500/20 via-blue-600/10 to-transparent',
    border: 'border-blue-500/40 hover:border-blue-400',
    text: 'text-blue-400 group-hover:text-blue-300',
    glow: 'shadow-[0_0_16px_rgba(59,130,246,0.25)]',
  },
  indigo: {
    bg: 'from-indigo-500/20 via-indigo-600/10 to-transparent',
    border: 'border-indigo-500/40 hover:border-indigo-400',
    text: 'text-indigo-400 group-hover:text-indigo-300',
    glow: 'shadow-[0_0_16px_rgba(99,102,241,0.25)]',
  },
  cyan: {
    bg: 'from-cyan-500/20 via-cyan-600/10 to-transparent',
    border: 'border-cyan-500/40 hover:border-cyan-400',
    text: 'text-cyan-400 group-hover:text-cyan-300',
    glow: 'shadow-[0_0_16px_rgba(6,182,212,0.25)]',
  },
  purple: {
    bg: 'from-purple-500/20 via-purple-600/10 to-transparent',
    border: 'border-purple-500/40 hover:border-purple-400',
    text: 'text-purple-400 group-hover:text-purple-300',
    glow: 'shadow-[0_0_16px_rgba(168,85,247,0.25)]',
  },
  emerald: {
    bg: 'from-emerald-500/20 via-emerald-600/10 to-transparent',
    border: 'border-emerald-500/40 hover:border-emerald-400',
    text: 'text-emerald-400 group-hover:text-emerald-300',
    glow: 'shadow-[0_0_16px_rgba(16,185,129,0.25)]',
  },
  amber: {
    bg: 'from-amber-500/20 via-amber-600/10 to-transparent',
    border: 'border-amber-500/40 hover:border-amber-400',
    text: 'text-amber-400 group-hover:text-amber-300',
    glow: 'shadow-[0_0_16px_rgba(245,158,11,0.25)]',
  },
  red: {
    bg: 'from-red-500/20 via-red-600/10 to-transparent',
    border: 'border-red-500/40 hover:border-red-400',
    text: 'text-red-400 group-hover:text-red-300',
    glow: 'shadow-[0_0_16px_rgba(239,68,68,0.25)]',
  },
};

const SIZES = {
  sm: {
    box: 'h-7 w-7 rounded-lg',
    iconSize: 14,
  },
  md: {
    box: 'h-9 w-9 rounded-xl',
    iconSize: 18,
  },
  lg: {
    box: 'h-11 w-11 rounded-2xl',
    iconSize: 22,
  },
  xl: {
    box: 'h-14 w-14 rounded-2xl',
    iconSize: 28,
  },
};

export function HologramIcon({
  icon: Icon,
  variant = 'blue',
  size = 'md',
  className = '',
  glow = true,
}: HologramIconProps) {
  const v = VARIANTS[variant];
  const s = SIZES[size];

  return (
    <div
      className={`relative flex items-center justify-center border bg-gradient-to-br backdrop-blur-xl transition-all duration-200 ${
        s.box
      } ${v.bg} ${v.border} ${glow ? v.glow : ''} ${className}`}
    >
      <Icon size={s.iconSize} className={`${v.text} transition-colors`} strokeWidth={1.8} />
    </div>
  );
}
