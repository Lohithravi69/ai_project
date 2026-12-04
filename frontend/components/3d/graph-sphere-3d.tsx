'use client';

import { useEffect, useRef } from 'react';
import * as THREE from 'three';

interface GraphSphere3DProps {
  repositoryName?: string;
  nodeCount?: number;
}

export function GraphSphere3D({ repositoryName = 'Repository Graph', nodeCount = 60 }: GraphSphere3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const width = container.clientWidth || 320;
    const height = container.clientHeight || 260;

    // Scene, Camera, Renderer
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    camera.position.z = 5.5;

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // 3D Sphere of Nodes & Links
    const sphereGroup = new THREE.Group();
    scene.add(sphereGroup);

    const radius = 2.0;
    const vertices: THREE.Vector3[] = [];
    const colors: THREE.Color[] = [];
    const colorPalette = [
      new THREE.Color('#3b82f6'), // Blue
      new THREE.Color('#6366f1'), // Indigo
      new THREE.Color('#10b981'), // Emerald
      new THREE.Color('#06b6d4'), // Cyan
      new THREE.Color('#8b5cf6'), // Purple
    ];

    // Generate Fibonnaci Sphere Points
    const phi = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < nodeCount; i++) {
      const y = 1 - (i / (nodeCount - 1)) * 2;
      const r = Math.sqrt(1 - y * y);
      const theta = phi * i;

      const x = Math.cos(theta) * r;
      const z = Math.sin(theta) * r;

      const vec = new THREE.Vector3(x * radius, y * radius, z * radius);
      vertices.push(vec);
      colors.push(colorPalette[i % colorPalette.length]);
    }

    // Node Points
    const pointsGeo = new THREE.BufferGeometry().setFromPoints(vertices);
    const colorsFloat = new Float32Array(nodeCount * 3);
    colors.forEach((c, idx) => {
      colorsFloat[idx * 3] = c.r;
      colorsFloat[idx * 3 + 1] = c.g;
      colorsFloat[idx * 3 + 2] = c.b;
    });
    pointsGeo.setAttribute('color', new THREE.BufferAttribute(colorsFloat, 3));

    const pointsMat = new THREE.PointsMaterial({
      size: 0.14,
      vertexColors: true,
      transparent: true,
      opacity: 0.9,
    });
    const points = new THREE.Points(pointsGeo, pointsMat);
    sphereGroup.add(points);

    // Connecting Lines Geometry
    const lineIndices: number[] = [];
    for (let i = 0; i < vertices.length; i++) {
      for (let j = i + 1; j < vertices.length; j++) {
        if (vertices[i].distanceTo(vertices[j]) < 1.15) {
          lineIndices.push(i, j);
        }
      }
    }

    const linesGeo = new THREE.BufferGeometry().setFromPoints(vertices);
    linesGeo.setIndex(lineIndices);
    const linesMat = new THREE.LineBasicMaterial({
      color: 0x3b82f6,
      transparent: true,
      opacity: 0.25,
    });
    const lines = new THREE.LineSegments(linesGeo, linesMat);
    sphereGroup.add(lines);

    // Outer Glowing Wireframe Cage
    const wireGeo = new THREE.IcosahedronGeometry(radius * 1.05, 1);
    const wireMat = new THREE.MeshBasicMaterial({
      color: 0x6366f1,
      wireframe: true,
      transparent: true,
      opacity: 0.12,
    });
    const wireframe = new THREE.Mesh(wireGeo, wireMat);
    sphereGroup.add(wireframe);

    // Orbital Ring
    const ringGeo = new THREE.TorusGeometry(radius * 1.25, 0.015, 8, 48);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0x06b6d4,
      transparent: true,
      opacity: 0.4,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI / 3;
    sphereGroup.add(ring);

    // Interaction & Animation
    let isDragging = false;
    let prevMousePos = { x: 0, y: 0 };
    let rotSpeed = { x: 0, y: 0.005 };

    const onMouseDown = (e: MouseEvent) => {
      isDragging = true;
      prevMousePos = { x: e.clientX, y: e.clientY };
    };

    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const dx = e.clientX - prevMousePos.x;
      const dy = e.clientY - prevMousePos.y;
      sphereGroup.rotation.y += dx * 0.008;
      sphereGroup.rotation.x += dy * 0.008;
      prevMousePos = { x: e.clientX, y: e.clientY };
    };

    const onMouseUp = () => {
      isDragging = false;
    };

    const dom = renderer.domElement;
    dom.addEventListener('mousedown', onMouseDown);
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);

    let animId: number;
    const animate = () => {
      if (!isDragging) {
        sphereGroup.rotation.y += rotSpeed.y;
        sphereGroup.rotation.x += 0.001;
        ring.rotation.z += 0.003;
      }
      renderer.render(scene, camera);
      animId = requestAnimationFrame(animate);
    };
    animate();

    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth || 320;
      const h = container.clientHeight || 260;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      cancelAnimationFrame(animId);
      dom.removeEventListener('mousedown', onMouseDown);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      window.removeEventListener('resize', handleResize);
      if (container.contains(dom)) {
        container.removeChild(dom);
      }
      renderer.dispose();
    };
  }, [nodeCount]);

  return (
    <div className="relative flex flex-col items-center justify-center overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-b from-[#0c1324]/90 to-[#070b16]/90 p-4 shadow-xl backdrop-blur-xl">
      <div className="flex w-full items-center justify-between pb-2 border-b border-white/5">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-blue-400 animate-ping" />
          <span className="text-xs font-bold text-white tracking-wide">3D Neural Code Topology</span>
        </div>
        <span className="text-[10px] text-white/40">{repositoryName}</span>
      </div>

      <div ref={mountRef} className="h-60 w-full cursor-grab active:cursor-grabbing" />

      <div className="flex w-full items-center justify-between text-[10px] text-white/40 pt-1 border-t border-white/5">
        <span>Nodes: {nodeCount} AST Clusters</span>
        <span>🔄 Drag to Rotate 3D Sphere</span>
      </div>
    </div>
  );
}
