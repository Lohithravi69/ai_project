'use client';

import { useEffect, useRef, useState } from 'react';

interface MetricItem {
  label: string;
  value: string | number;
  icon: string;
  color: string;
}

interface HolographicCube3DProps {
  metrics?: MetricItem[];
}

export function HolographicCube3D({ metrics }: HolographicCube3DProps) {
  const cubeRef = useRef<HTMLDivElement | null>(null);
  const [rot, setRot] = useState({ x: -15, y: 35 });
  const [isDragging, setIsDragging] = useState(false);
  const lastMousePos = useRef({ x: 0, y: 0 });

  useEffect(() => {
    let frameId: number;
    let autoRotY = rot.y;

    const animate = () => {
      if (!isDragging) {
        autoRotY += 0.35;
        setRot((prev) => ({ ...prev, y: autoRotY }));
      }
      frameId = requestAnimationFrame(animate);
    };

    frameId = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frameId);
  }, [isDragging]);

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    lastMousePos.current = { x: e.clientX, y: e.clientY };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    const dx = e.clientX - lastMousePos.current.x;
    const dy = e.clientY - lastMousePos.current.y;
    setRot((prev) => ({
      x: Math.max(-60, Math.min(60, prev.x - dy * 0.5)),
      y: prev.y + dx * 0.5,
    }));
    lastMousePos.current = { x: e.clientX, y: e.clientY };
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const defaultMetrics: MetricItem[] = metrics || [
    { label: 'AST Parser', value: 'Active', icon: '⚡', color: 'from-blue-500/30 to-indigo-600/30' },
    { label: 'Vector Store', value: 'ChromaDB', icon: '🧠', color: 'from-emerald-500/30 to-teal-600/30' },
    { label: 'Biometrics', value: 'TPM Secured', icon: '🛡️', color: 'from-purple-500/30 to-pink-600/30' },
    { label: 'RAG Copilot', value: 'Online', icon: '🤖', color: 'from-cyan-500/30 to-blue-600/30' },
  ];

  return (
    <div
      className="relative flex h-64 w-full items-center justify-center select-none cursor-grab active:cursor-grabbing overflow-hidden"
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      style={{ perspective: '1000px' }}
    >
      {/* Ambient background glow */}
      <div className="absolute h-48 w-48 rounded-full bg-blue-600/20 blur-[70px] animate-pulse" />
      <div className="absolute h-36 w-36 rounded-full bg-indigo-500/20 blur-[50px]" />

      {/* 3D Rotating Cube Container */}
      <div
        ref={cubeRef}
        className="relative h-36 w-36 transition-transform duration-75"
        style={{
          transformStyle: 'preserve-3d',
          transform: `rotateX(${rot.x}deg) rotateY(${rot.y}deg)`,
        }}
      >
        {/* Face 1: FRONT */}
        <div
          className="absolute inset-0 flex flex-col items-center justify-center rounded-2xl border border-blue-500/40 bg-gradient-to-br from-blue-950/80 to-black/90 p-3 shadow-[0_0_20px_rgba(59,130,246,0.3)] backdrop-blur-md"
          style={{ transform: 'translateZ(72px)' }}
        >
          <span className="text-2xl mb-1">{defaultMetrics[0].icon}</span>
          <div className="text-[10px] uppercase tracking-wider text-blue-400 font-bold">
            {defaultMetrics[0].label}
          </div>
          <div className="text-xs font-bold text-white mt-0.5">{defaultMetrics[0].value}</div>
        </div>

        {/* Face 2: BACK */}
        <div
          className="absolute inset-0 flex flex-col items-center justify-center rounded-2xl border border-emerald-500/40 bg-gradient-to-br from-emerald-950/80 to-black/90 p-3 shadow-[0_0_20px_rgba(16,185,129,0.3)] backdrop-blur-md"
          style={{ transform: 'rotateY(180deg) translateZ(72px)' }}
        >
          <span className="text-2xl mb-1">{defaultMetrics[1].icon}</span>
          <div className="text-[10px] uppercase tracking-wider text-emerald-400 font-bold">
            {defaultMetrics[1].label}
          </div>
          <div className="text-xs font-bold text-white mt-0.5">{defaultMetrics[1].value}</div>
        </div>

        {/* Face 3: RIGHT */}
        <div
          className="absolute inset-0 flex flex-col items-center justify-center rounded-2xl border border-purple-500/40 bg-gradient-to-br from-purple-950/80 to-black/90 p-3 shadow-[0_0_20px_rgba(168,85,247,0.3)] backdrop-blur-md"
          style={{ transform: 'rotateY(90deg) translateZ(72px)' }}
        >
          <span className="text-2xl mb-1">{defaultMetrics[2].icon}</span>
          <div className="text-[10px] uppercase tracking-wider text-purple-400 font-bold">
            {defaultMetrics[2].label}
          </div>
          <div className="text-xs font-bold text-white mt-0.5">{defaultMetrics[2].value}</div>
        </div>

        {/* Face 4: LEFT */}
        <div
          className="absolute inset-0 flex flex-col items-center justify-center rounded-2xl border border-cyan-500/40 bg-gradient-to-br from-cyan-950/80 to-black/90 p-3 shadow-[0_0_20px_rgba(6,182,212,0.3)] backdrop-blur-md"
          style={{ transform: 'rotateY(-90deg) translateZ(72px)' }}
        >
          <span className="text-2xl mb-1">{defaultMetrics[3].icon}</span>
          <div className="text-[10px] uppercase tracking-wider text-cyan-400 font-bold">
            {defaultMetrics[3].label}
          </div>
          <div className="text-xs font-bold text-white mt-0.5">{defaultMetrics[3].value}</div>
        </div>

        {/* Face 5: TOP */}
        <div
          className="absolute inset-0 flex items-center justify-center rounded-2xl border border-blue-400/20 bg-black/80"
          style={{ transform: 'rotateX(90deg) translateZ(72px)' }}
        >
          <div className="h-10 w-10 rounded-full border border-blue-400/40 animate-ping" />
        </div>

        {/* Face 6: BOTTOM */}
        <div
          className="absolute inset-0 flex items-center justify-center rounded-2xl border border-blue-400/20 bg-black/80 shadow-[0_0_30px_rgba(59,130,246,0.2)]"
          style={{ transform: 'rotateX(-90deg) translateZ(72px)' }}
        />
      </div>

      {/* Interactive Drag Hint */}
      <div className="pointer-events-none absolute bottom-2 flex items-center gap-1.5 text-[10px] text-white/40">
        <span>🔄 Click & Drag 3D Engine Core</span>
      </div>
    </div>
  );
}
