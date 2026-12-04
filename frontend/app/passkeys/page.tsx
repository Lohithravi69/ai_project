'use client';

import { PasskeyManager } from '../../components/passkey-manager';
import Link from 'next/link';

export default function PasskeysPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {/* Header section */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30 text-sm">
              🛡️
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              Security & Biometric Sensors
            </h1>
          </div>
          <p className="mt-1 text-xs text-white/60 sm:text-sm">
            Manage your hardware fingerprint sensors, Windows Hello authenticators, and master PIN.
          </p>
        </div>

        <Link
          href="/"
          className="inline-flex items-center gap-1.5 self-start rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-white/70 transition hover:bg-white/10 hover:text-white"
        >
          ← Back to Dashboard
        </Link>
      </div>

      <PasskeyManager />
    </div>
  );
}
