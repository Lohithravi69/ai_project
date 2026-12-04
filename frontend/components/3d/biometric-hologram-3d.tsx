'use client';

import { useEffect, useRef, useState } from 'react';

interface BiometricHologram3DProps {
  busy?: boolean;
  onClick?: () => void;
  statusText?: string;
  isEnrolled?: boolean;
}

export function BiometricHologram3D({
  busy = false,
  onClick,
  statusText = 'Touch sensor to scan',
  isEnrolled = false,
}: BiometricHologram3DProps) {
  const [tilt, setTilt] = useState({ x: 0, y: 0 });
  const containerRef = useRef<HTMLDivElement | null>(null);

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width - 0.5) * 30;
    const y = ((e.clientY - rect.top) / rect.height - 0.5) * -30;
    setTilt({ x: y, y: x });
  };

  const handleMouseLeave = () => {
    setTilt({ x: 0, y: 0 });
  };

  return (
    <div
      ref={containerRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className="relative flex flex-col items-center justify-center p-6 select-none"
      style={{ perspective: '1200px' }}
    >
      {/* Ambient background volumetric lighting */}
      <div className="absolute h-56 w-56 rounded-full bg-blue-600/20 blur-[90px] animate-pulse" />
      <div className="absolute h-40 w-40 rounded-full bg-cyan-500/15 blur-[60px]" />

      {/* 3D Gyroscopic Sensor Rig */}
      <div
        onClick={onClick}
        className={`group relative flex h-48 w-48 items-center justify-center rounded-full transition-transform duration-200 cursor-pointer ${
          busy ? 'scale-95' : 'hover:scale-105'
        }`}
        style={{
          transformStyle: 'preserve-3d',
          transform: `rotateX(${tilt.x}deg) rotateY(${tilt.y}deg)`,
        }}
      >
        {/* Outer 3D Gyro Ring */}
        <div
          className="absolute inset-0 rounded-full border-2 border-dashed border-blue-500/40 animate-spin"
          style={{ animationDuration: '24s', transform: 'translateZ(10px)' }}
        />

        {/* Middle 3D Gyro Ring (Counter-rotating) */}
        <div
          className="absolute inset-3 rounded-full border border-cyan-400/50 animate-spin"
          style={{ animationDuration: '14s', animationDirection: 'reverse', transform: 'translateZ(25px)' }}
        />

        {/* Inner Holographic Sensor Pad */}
        <div
          className={`relative flex h-32 w-32 items-center justify-center rounded-full border-2 transition-all duration-300 shadow-2xl ${
            busy
              ? 'border-cyan-400 bg-cyan-950/60 shadow-[0_0_40px_rgba(6,182,212,0.7)]'
              : 'border-blue-500/60 bg-gradient-to-b from-blue-950/70 to-black/90 shadow-[0_0_25px_rgba(59,130,246,0.4)] group-hover:border-cyan-400 group-hover:shadow-[0_0_35px_rgba(6,182,212,0.5)]'
          }`}
          style={{ transform: 'translateZ(40px)' }}
        >
          {/* Laser Depth Sweep Grid */}
          <div
            className={`pointer-events-none absolute inset-0 rounded-full overflow-hidden ${
              busy ? 'opacity-100' : 'opacity-40 group-hover:opacity-80'
            }`}
          >
            <div className="h-full w-full bg-[radial-gradient(#22d3ee_1px,transparent_1px)] [background-size:12px_12px] opacity-30" />
            <div
              className={`absolute inset-x-0 h-1 bg-gradient-to-r from-transparent via-cyan-400 to-transparent shadow-[0_0_12px_#22d3ee] ${
                busy ? 'animate-bounce' : 'animate-pulse'
              }`}
            />
          </div>

          {/* Floating 3D Fingerprint Vector Icon */}
          <svg
            className={`h-16 w-16 transition-all duration-300 ${
              busy
                ? 'text-cyan-300 scale-110 drop-shadow-[0_0_15px_#22d3ee]'
                : 'text-blue-400 group-hover:text-cyan-300 group-hover:drop-shadow-[0_0_10px_#38bdf8]'
            }`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            style={{ transform: 'translateZ(20px)' }}
          >
            <path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4" />
            <path d="M14 13.12c0 2.38 0 6.38-1 8.88" />
            <path d="M17.29 21.02c.12-.6.43-2.3.5-3.02" />
            <path d="M2 12a10 10 0 0 1 18-6" />
            <path d="M2 16h.01" />
            <path d="M21.8 16c.2-2 .131-5.354 0-6" />
            <path d="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2" />
            <path d="M8.65 22c.21-.66.45-1.32.57-2" />
            <path d="M9 6.8a6 6 0 0 1 9 5.2v2" />
          </svg>
        </div>

        {/* 3D Depth Rings floating above */}
        <div
          className="pointer-events-none absolute -inset-2 rounded-full border border-blue-400/20"
          style={{ transform: 'translateZ(-15px)' }}
        />
      </div>

      {/* Holographic Status Indicator */}
      <div className="mt-5 text-center space-y-1 z-10">
        <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-950/30 px-3 py-1 text-xs text-cyan-300 backdrop-blur-md shadow-[0_0_15px_rgba(6,182,212,0.15)]">
          <span className="h-2 w-2 rounded-full bg-cyan-400 animate-ping" />
          <span>{busy ? 'Scanning Biometric Reader…' : isEnrolled ? 'Hardware Sensor Armed' : 'Ready to Pair'}</span>
        </div>
        <p className="text-xs text-white/50">{statusText}</p>
      </div>
    </div>
  );
}
