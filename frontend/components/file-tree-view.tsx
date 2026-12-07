'use client';

import React, { useState, useMemo, useEffect } from 'react';
import {
  Folder,
  FolderOpen,
  FileCode,
  FileText,
  ChevronRight,
  ChevronDown,
  Layers,
  Sparkles,
  Terminal,
  Settings,
  Database,
  FileJson,
} from 'lucide-react';
import type { FileSummary } from '../lib/types';
import { Badge } from './ui/badge';

export interface FileTreeNode {
  name: string;
  path: string;
  isFolder: boolean;
  children: FileTreeNode[];
  file?: FileSummary;
}

/**
 * Normalizes raw file paths across all OS conventions, drive letters, and storage prefixes.
 */
export function normalizeTreePath(rawPath: string, repoName?: string): string {
  let p = rawPath.replace(/\\/g, '/');

  // Strip Windows drive letters like C:/, c:/
  p = p.replace(/^[a-zA-Z]:\//, '');

  // Strip leading slashes and ./
  p = p.replace(/^\.?\/+/, '');

  // Strip storage repo folder prefixes if present (e.g. data/repos/owner/repo/ or repos/owner/repo/)
  p = p.replace(/^(?:data\/repos|repos)\/[^/]+\/[^/]+\//, '');

  if (repoName) {
    const cleanRepo = repoName.replace(/\\/g, '/').replace(/^\.?\/+/, '');
    const repoShort = cleanRepo.split('/').pop() || cleanRepo;

    if (p.startsWith(cleanRepo + '/')) {
      p = p.slice(cleanRepo.length + 1);
    } else if (p.startsWith(repoShort + '/')) {
      p = p.slice(repoShort.length + 1);
    }
  }

  // Final trim of leading slashes
  return p.replace(/^\.?\/+/, '');
}

/**
 * Builds a hierarchical tree of folder and file nodes from a flat list of FileSummary objects.
 */
export function buildFileTree(files: FileSummary[], repoName?: string): FileTreeNode[] {
  const rootNodes: FileTreeNode[] = [];

  for (const file of files) {
    const cleanPath = normalizeTreePath(file.path, repoName);
    const segments = cleanPath.split('/').filter(Boolean);

    if (segments.length === 0) continue;

    let currentChildren = rootNodes;
    let accumulatedPath = '';

    for (let i = 0; i < segments.length; i++) {
      const segment = segments[i];
      const isLast = i === segments.length - 1;
      accumulatedPath = accumulatedPath ? `${accumulatedPath}/${segment}` : segment;

      if (isLast) {
        // File node (prevent duplicate children)
        const existing = currentChildren.find((n) => !n.isFolder && (n.name === segment || n.path === file.path));
        if (!existing) {
          currentChildren.push({
            name: segment,
            path: file.path, // Preserves canonical path for backend API fetches
            isFolder: false,
            children: [],
            file,
          });
        }
      } else {
        // Folder node
        let folderNode = currentChildren.find((n) => n.isFolder && n.name === segment);
        if (!folderNode) {
          folderNode = {
            name: segment,
            path: accumulatedPath,
            isFolder: true,
            children: [],
          };
          currentChildren.push(folderNode);
        }
        currentChildren = folderNode.children;
      }
    }
  }

  // Sort nodes recursively: Folders first (A-Z), then Files (A-Z)
  function sortNodes(nodes: FileTreeNode[]) {
    nodes.sort((a, b) => {
      if (a.isFolder && !b.isFolder) return -1;
      if (!a.isFolder && b.isFolder) return 1;
      return a.name.localeCompare(b.name, undefined, { sensitivity: 'base' });
    });
    for (const node of nodes) {
      if (node.isFolder) {
        sortNodes(node.children);
      }
    }
  }

  sortNodes(rootNodes);
  return rootNodes;
}

/**
 * Returns specialized visual icons tailored to every programming language and file format.
 */
function getFileIcon(name: string, language?: string) {
  const lower = name.toLowerCase();

  // 1. Documentation & Markdown
  if (lower.endsWith('readme.md') || lower === 'readme') {
    return <FileText size={13} className="text-yellow-400 shrink-0" />;
  }
  if (lower.endsWith('.md') || lower.endsWith('.markdown') || lower.endsWith('.txt') || lower.endsWith('.rst')) {
    return <FileText size={13} className="text-yellow-300/90 shrink-0" />;
  }

  // 2. Java / JVM
  if (lower.endsWith('.java') || lower.endsWith('.class') || lower.endsWith('.jar') || lower.endsWith('.gradle')) {
    return <FileCode size={13} className="text-orange-400 shrink-0" />;
  }

  // 3. Python
  if (lower.endsWith('.py') || lower.endsWith('.pyw') || lower.endsWith('.ipynb')) {
    return <FileCode size={13} className="text-yellow-400 shrink-0" />;
  }

  // 4. TypeScript & React
  if (lower.endsWith('.tsx') || lower.endsWith('.ts') || lower.endsWith('.d.ts')) {
    return <FileCode size={13} className="text-blue-400 shrink-0" />;
  }

  // 5. JavaScript
  if (lower.endsWith('.jsx') || lower.endsWith('.js') || lower.endsWith('.mjs') || lower.endsWith('.cjs')) {
    return <FileCode size={13} className="text-amber-300 shrink-0" />;
  }

  // 6. Go
  if (lower.endsWith('.go') || lower.endsWith('.mod')) {
    return <FileCode size={13} className="text-cyan-400 shrink-0" />;
  }

  // 7. Rust
  if (lower.endsWith('.rs') || lower.endsWith('.toml')) {
    return <FileCode size={13} className="text-rose-400 shrink-0" />;
  }

  // 8. C / C++ / C#
  if (
    lower.endsWith('.c') ||
    lower.endsWith('.cpp') ||
    lower.endsWith('.cc') ||
    lower.endsWith('.h') ||
    lower.endsWith('.hpp') ||
    lower.endsWith('.cs')
  ) {
    return <FileCode size={13} className="text-indigo-400 shrink-0" />;
  }

  // 9. Web Styling (CSS, SCSS, HTML)
  if (lower.endsWith('.css') || lower.endsWith('.scss') || lower.endsWith('.sass') || lower.endsWith('.less')) {
    return <FileCode size={13} className="text-pink-400 shrink-0" />;
  }
  if (lower.endsWith('.html') || lower.endsWith('.htm')) {
    return <FileCode size={13} className="text-orange-500 shrink-0" />;
  }

  // 10. Data & Configuration (JSON, YAML, ENV, INI, XML)
  if (lower.endsWith('.json')) {
    return <FileJson size={13} className="text-amber-400 shrink-0" />;
  }
  if (lower.endsWith('.yaml') || lower.endsWith('.yml') || lower.endsWith('.toml') || lower.endsWith('.ini')) {
    return <Settings size={13} className="text-emerald-400 shrink-0" />;
  }
  if (lower.startsWith('.env') || lower.endsWith('.env')) {
    return <Settings size={13} className="text-amber-300 shrink-0" />;
  }
  if (lower.endsWith('.sql') || lower.endsWith('.db') || lower.endsWith('.sqlite')) {
    return <Database size={13} className="text-emerald-400 shrink-0" />;
  }

  // 11. Scripts & DevOps (Shell, Docker, Git)
  if (
    lower.endsWith('.sh') ||
    lower.endsWith('.bash') ||
    lower.endsWith('.zsh') ||
    lower.endsWith('.ps1') ||
    lower.endsWith('.bat') ||
    lower.endsWith('.cmd')
  ) {
    return <Terminal size={13} className="text-emerald-400 shrink-0" />;
  }
  if (lower.includes('dockerfile') || lower.startsWith('.docker') || lower.startsWith('.git')) {
    return <Settings size={13} className="text-cyan-300 shrink-0" />;
  }

  // Default fallback
  return <FileText size={13} className="text-white/40 shrink-0" />;
}

interface FileTreeItemProps {
  node: FileTreeNode;
  depth: number;
  selectedPath: string | null;
  onSelectFile: (path: string, file?: FileSummary) => void;
  expandedFolders: Set<string>;
  toggleFolder: (path: string) => void;
}

function FileTreeItem({
  node,
  depth,
  selectedPath,
  onSelectFile,
  expandedFolders,
  toggleFolder,
}: FileTreeItemProps) {
  if (node.isFolder) {
    const isExpanded = expandedFolders.has(node.path);
    const totalFiles = countFiles(node);

    return (
      <div className="select-none">
        <button
          type="button"
          onClick={() => toggleFolder(node.path)}
          className="group flex w-full items-center justify-between rounded-lg py-1 px-1.5 text-left text-xs transition cursor-pointer hover:bg-white/[0.05] text-white/80 hover:text-white"
        >
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="text-white/40 group-hover:text-white/80 transition-colors">
              {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            </span>
            {isExpanded ? (
              <FolderOpen size={13} className="text-blue-400 shrink-0" />
            ) : (
              <Folder size={13} className="text-blue-400/80 shrink-0" />
            )}
            <span className="truncate font-mono text-[11px] font-semibold text-white/90 group-hover:text-blue-300 transition-colors">
              {node.name}
            </span>
          </div>

          <span className="text-[9px] font-mono text-white/30 group-hover:text-white/50 bg-white/[0.03] px-1.5 py-0.5 rounded">
            {totalFiles} {totalFiles === 1 ? 'file' : 'files'}
          </span>
        </button>

        {isExpanded && (
          <div className="relative border-l border-white/10 ml-3 pl-1.5 my-0.5 space-y-0.5">
            {node.children.map((child, idx) => (
              <FileTreeItem
                key={`${child.path}-${idx}`}
                node={child}
                depth={depth + 1}
                selectedPath={selectedPath}
                onSelectFile={onSelectFile}
                expandedFolders={expandedFolders}
                toggleFolder={toggleFolder}
              />
            ))}
          </div>
        )}
      </div>
    );
  }

  // File item
  const isSelected = selectedPath === node.path;
  const funcsCount = Array.isArray(node.file?.symbols_json?.functions) ? node.file.symbols_json.functions.length : 0;
  const classesCount = Array.isArray(node.file?.symbols_json?.classes) ? node.file.symbols_json.classes.length : 0;

  return (
    <button
      type="button"
      onClick={() => onSelectFile(node.path, node.file)}
      className={`group flex w-full items-center justify-between rounded-lg py-1 px-1.5 text-left text-xs transition cursor-pointer ${
        isSelected
          ? 'bg-blue-600/20 text-white font-semibold border border-blue-500/40 shadow-sm'
          : 'text-white/70 hover:bg-white/[0.04] hover:text-white border border-transparent'
      }`}
    >
      <div className="flex items-center gap-1.5 min-w-0">
        <span className="w-3" /> {/* Fixed indent spacer aligning with folder chevron */}
        {getFileIcon(node.name, node.file?.language)}
        <span className="truncate font-mono text-[11px] group-hover:text-blue-300 transition-colors">
          {node.name}
        </span>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        {classesCount > 0 && (
          <span className="text-[8px] font-mono text-purple-400/90 bg-purple-500/10 px-1 py-0.2 rounded">
            {classesCount} {classesCount === 1 ? 'class' : 'classes'}
          </span>
        )}
        {funcsCount > 0 && (
          <span className="text-[8px] font-mono text-cyan-400/90 bg-cyan-500/10 px-1 py-0.2 rounded">
            {funcsCount} {funcsCount === 1 ? 'func' : 'funcs'}
          </span>
        )}
        {node.file?.language && node.file.language !== 'text' && node.file.language !== 'unknown' && (
          <Badge
            variant="outline"
            className="text-[8px] uppercase px-1 py-0 font-mono border-white/10 text-white/40"
          >
            {node.file.language}
          </Badge>
        )}
      </div>
    </button>
  );
}

function countFiles(folder: FileTreeNode): number {
  let count = 0;
  for (const child of folder.children) {
    if (child.isFolder) {
      count += countFiles(child);
    } else {
      count += 1;
    }
  }
  return count;
}

function getAllFolderPaths(nodes: FileTreeNode[]): string[] {
  const paths: string[] = [];
  for (const node of nodes) {
    if (node.isFolder) {
      paths.push(node.path);
      paths.push(...getAllFolderPaths(node.children));
    }
  }
  return paths;
}

export interface FileTreeViewProps {
  files: FileSummary[];
  repositoryName?: string;
  selectedPath: string | null;
  onSelectFile: (path: string, file?: FileSummary) => void;
  searchQuery?: string;
}

export function FileTreeView({
  files,
  repositoryName,
  selectedPath,
  onSelectFile,
  searchQuery = '',
}: FileTreeViewProps) {
  const tree = useMemo(() => buildFileTree(files, repositoryName), [files, repositoryName]);
  const allFolderPaths = useMemo(() => getAllFolderPaths(tree), [tree]);

  // Default: Folders are collapsed (hidden) by default
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set());

  // Auto-expand only the parent folders leading to the selected active file (if any)
  useEffect(() => {
    if (!selectedPath) return;
    const cleanPath = normalizeTreePath(selectedPath, repositoryName);
    const segments = cleanPath.split('/').filter(Boolean);
    if (segments.length > 1) {
      const parentPaths = new Set<string>();
      let acc = '';
      for (let i = 0; i < segments.length - 1; i++) {
        acc = acc ? `${acc}/${segments[i]}` : segments[i];
        parentPaths.add(acc);
      }
      setExpandedFolders((prev) => {
        const next = new Set(prev);
        parentPaths.forEach((p) => next.add(p));
        return next;
      });
    }
  }, [selectedPath, repositoryName]);

  // If search query is entered, auto-expand all folders to reveal matching results
  useEffect(() => {
    if (searchQuery.trim()) {
      setExpandedFolders(new Set(allFolderPaths));
    }
  }, [searchQuery, allFolderPaths]);

  function toggleFolder(folderPath: string) {
    setExpandedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(folderPath)) {
        next.delete(folderPath);
      } else {
        next.add(folderPath);
      }
      return next;
    });
  }

  function expandAll() {
    setExpandedFolders(new Set(allFolderPaths));
  }

  function collapseAll() {
    setExpandedFolders(new Set());
  }

  // Filter tree based on search query
  const filteredTree = useMemo(() => {
    const q = searchQuery.toLowerCase().trim();
    if (!q) return tree;

    function filterNode(node: FileTreeNode): FileTreeNode | null {
      if (node.isFolder) {
        const filteredChildren = node.children
          .map(filterNode)
          .filter((n): n is FileTreeNode => n !== null);
        if (filteredChildren.length > 0 || node.name.toLowerCase().includes(q)) {
          return { ...node, children: filteredChildren };
        }
        return null;
      }
      if (node.name.toLowerCase().includes(q) || node.path.toLowerCase().includes(q)) {
        return node;
      }
      return null;
    }

    return tree.map(filterNode).filter((n): n is FileTreeNode => n !== null);
  }, [tree, searchQuery]);

  return (
    <div className="flex flex-col h-full select-none">
      {/* Tree Quick Controls */}
      <div className="flex items-center justify-between px-2 py-1 mb-1 border-b border-white/5 text-[10px] text-white/40">
        <span className="font-mono flex items-center gap-1">
          <Layers size={10} className="text-blue-400" />
          <span>Hierarchy Tree ({files.length} items)</span>
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={expandAll}
            className="hover:text-blue-300 transition-colors cursor-pointer"
          >
            Expand All
          </button>
          <span>•</span>
          <button
            type="button"
            onClick={collapseAll}
            className="hover:text-blue-300 transition-colors cursor-pointer"
          >
            Collapse All
          </button>
        </div>
      </div>

      {/* Hierarchical Nodes */}
      <div className="space-y-0.5 flex-1 overflow-y-auto pr-0.5">
        {filteredTree.length === 0 ? (
          <div className="p-6 text-center text-xs text-white/40">No matching files found.</div>
        ) : (
          filteredTree.map((node, idx) => (
            <FileTreeItem
              key={`${node.path}-${idx}`}
              node={node}
              depth={0}
              selectedPath={selectedPath}
              onSelectFile={onSelectFile}
              expandedFolders={expandedFolders}
              toggleFolder={toggleFolder}
            />
          ))
        )}
      </div>
    </div>
  );
}
