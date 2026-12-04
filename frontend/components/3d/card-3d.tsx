'use client';

import { useRef, useState } from 'react';
import { cn } from '../../lib/cn';

interface Card3DProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  className?: string;
  intensity?: number;
}

export function Card3D({ children, className, intensity = 15, ...props }: Card3DProps) {
  const cardRef = useRef<HTMLDivElement | null>(null);
  const [rot, setRot] = useState({ x: 0, y: 0 });
  const [glare, setGlare] = useState({ x: 50, y: 50, opacity: 0 });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    const rotY = ((x / rect.width) - 0.5) * intensity;
    const rotX = -((y / rect.height) - 0.5) * intensity;

    setRot({ x: rotX, y: rotY });
    setGlare({
      x: (x / rect.width) * 100,
      y: (y / rect.height) * 100,
      opacity: 0.15,
    });
  };

  const handleMouseLeave = () => {
    setRot({ x: 0, y: 0 });
    setGlare((prev) => ({ ...prev, opacity: 0 }));
  };

  return (
    <div
      style={{ perspective: '1000px' }}
      className="transition-transform duration-150"
    >
      <div
        ref={cardRef}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
        className={cn(
          'relative rounded-2xl border border-white/10 bg-[#0c1324]/80 p-5 shadow-2xl backdrop-blur-2xl transition-all duration-200 ease-out overflow-hidden',
          className,
        )}
        style={{
          transformStyle: 'preserve-3d',
          transform: `rotateX(${rot.x}deg) rotateY(${rot.y}deg) translateZ(0px)`,
        }}
        {...props}
      >
        {/* Specular Glare Sheen Layer */}
        <div
          className="pointer-events-none absolute inset-0 transition-opacity duration-300"
          style={{
            opacity: glare.opacity,
            background: `radial-gradient(circle 250px at ${glare.x}% ${glare.y}%, rgba(255,255,255,0.4), transparent)`,
          }}
        />

        {/* Content with 3D Depth */}
        <div style={{ transform: 'translateZ(10px)' }}>{children}</div>
      </div>
    </div>
  );
}
