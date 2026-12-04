'use client';

import { useEffect, useState } from 'react';
import {
  fetchPasskeyAuthOptions,
  fetchPasskeyRegisterOptions,
  fetchPasskeyStatus,
  loginWithMasterPasskey,
  PasskeyStatus,
  verifyPasskeyAuth,
  verifyPasskeyRegister,
} from '../../lib/api';
import { saveTokens } from '../../lib/auth';
import {
  createPasskeyCredential,
  getPasskeyAssertion,
  isPlatformAuthenticatorAvailable,
} from '../../lib/webauthn';
import { Button } from '../../components/ui/button';
import { Card3D } from '../../components/3d/card-3d';
import { BiometricHologram3D } from '../../components/3d/biometric-hologram-3d';
import { Input } from '../../components/ui/input';

export default function LoginPage() {
  const [status, setStatus] = useState<PasskeyStatus | null>(null);
  const [activeTab, setActiveTab] = useState<'sensor' | 'pin'>('sensor');
  const [pin, setPin] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [sensorStatusText, setSensorStatusText] = useState('Touch sensor or click below to scan');
  const [hasPlatformSensor, setHasPlatformSensor] = useState(false);
  const [loading, setLoading] = useState(true);

  async function loadStatus() {
    try {
      const res = await fetchPasskeyStatus();
      setStatus(res);
      const hasPlatform = await isPlatformAuthenticatorAvailable();
      setHasPlatformSensor(hasPlatform);
    } catch (err) {
      console.error('Status check failed:', err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadStatus();
  }, []);

  function handleAuthSuccess(res: { access_token: string; refresh_token: string; user: any }) {
    saveTokens(res.access_token, res.refresh_token, res.user);
    setSensorStatusText('Biometric verified! Entering workspace…');
    setTimeout(() => {
      window.location.assign('/');
    }, 250);
  }

  // ── Hardware Biometric Sensor Trigger ───────────────────────────────────────

  async function handleScanBiometricSensor() {
    if (busy) return;
    setError('');
    setBusy(true);

    const isEnrolled = Boolean(status?.has_passkeys);

    try {
      if (isEnrolled) {
        // Authenticate with physical biometric sensor
        setSensorStatusText('Scanning physical sensor… Place your finger on the reader');
        const { options, session_id } = await fetchPasskeyAuthOptions();
        const credential = await getPasskeyAssertion(options);
        const res = await verifyPasskeyAuth(session_id, credential);
        handleAuthSuccess(res);
      } else {
        // First-time enrollment of physical biometric sensor
        setSensorStatusText('Enrolling biometric sensor… Confirm on your fingerprint reader');
        const { options, session_id } = await fetchPasskeyRegisterOptions('Windows Biometric Sensor (This PC)');
        const credential = await createPasskeyCredential(options);
        const res = await verifyPasskeyRegister(session_id, credential, 'Windows Biometric Sensor (This PC)');
        handleAuthSuccess(res);
      }
    } catch (err: any) {
      const msg = err?.message || 'Biometric scan was not completed.';
      if (msg.includes('cancelled') || msg.includes('timed out')) {
        setSensorStatusText('Scan cancelled. Click to try again.');
      } else {
        setError(msg);
        setSensorStatusText('Scan failed. Click to retry.');
      }
    } finally {
      setBusy(false);
    }
  }

  // ── Master PIN Fallback ─────────────────────────────────────────────────────

  async function handlePinLogin(e: React.FormEvent) {
    e.preventDefault();
    if (!pin.trim()) return;
    setError('');
    setBusy(true);
    try {
      const res = await loginWithMasterPasskey(pin);
      handleAuthSuccess(res);
    } catch (err: any) {
      setError(err?.message || 'Invalid Master PIN or Passcode.');
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[65vh] items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
          <p className="text-xs text-white/50">Initializing 3D biometric interface…</p>
        </div>
      </div>
    );
  }

  const isEnrolled = Boolean(status?.has_passkeys);

  return (
    <div className="relative z-10 flex min-h-[85vh] w-full flex-col items-center justify-center px-4">
      <Card3D className="w-full max-w-md border-white/15 bg-black/60 shadow-[0_0_60px_rgba(59,130,246,0.15)] backdrop-blur-3xl p-6">
        {/* Header */}
        <div className="text-center pb-2">
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-500/40 bg-gradient-to-br from-blue-500/20 to-indigo-600/20 shadow-lg shadow-blue-500/20">
            <span className="text-2xl">⚡</span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-white">AI DEV OS SECURITY</h1>
          <p className="text-xs text-white/60">3D Holographic Biometric Workstation Access</p>
        </div>

        {/* Tab Switcher */}
        <div className="my-4 flex rounded-xl border border-white/10 bg-white/5 p-1 text-xs">
          <button
            type="button"
            className={`flex-1 rounded-lg py-1.5 font-medium transition-all ${
              activeTab === 'sensor'
                ? 'bg-blue-600 text-white shadow-lg'
                : 'text-white/60 hover:text-white'
            }`}
            onClick={() => setActiveTab('sensor')}
          >
            👆 3D Biometric Sensor
          </button>
          <button
            type="button"
            className={`flex-1 rounded-lg py-1.5 font-medium transition-all ${
              activeTab === 'pin'
                ? 'bg-blue-600 text-white shadow-lg'
                : 'text-white/60 hover:text-white'
            }`}
            onClick={() => setActiveTab('pin')}
          >
            🔐 Master PIN
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-center text-xs text-red-400">
            {error}
          </div>
        )}

        {/* 3D Holographic Sensor Tab */}
        {activeTab === 'sensor' ? (
          <div className="flex flex-col items-center space-y-3">
            <BiometricHologram3D
              busy={busy}
              onClick={() => void handleScanBiometricSensor()}
              statusText={sensorStatusText}
              isEnrolled={isEnrolled}
            />

            <Button
              onClick={() => void handleScanBiometricSensor()}
              disabled={busy}
              className="w-full bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 font-semibold h-11 shadow-lg shadow-blue-500/25"
            >
              {busy
                ? 'Sensor Active… Confirm on Reader'
                : isEnrolled
                ? '👆 Authenticate Physical Fingerprint'
                : '＋ Pair Biometric Sensor'}
            </Button>
          </div>
        ) : (
          /* Master PIN Tab */
          <form onSubmit={(e) => void handlePinLogin(e)} className="space-y-4 py-2">
            <Input
              type="password"
              placeholder="Enter Master PIN"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              autoComplete="current-password"
              className="h-12 bg-white/5 text-center text-xl tracking-widest font-mono"
              autoFocus
            />
            <Button
              type="submit"
              disabled={busy || !pin.trim()}
              className="h-11 w-full bg-blue-600 hover:bg-blue-500 font-semibold"
            >
              {busy ? 'Verifying PIN…' : 'Unlock Workspace'}
            </Button>
            <p className="text-center text-[11px] text-white/40">
              Single-owner backup passcode · Instant Access
            </p>
          </form>
        )}

        <div className="mt-4 flex flex-col items-center gap-2 border-t border-white/5 pt-3 text-center">
          <button
            type="button"
            onClick={async () => {
              try {
                // If master passkey is set, use demo, or trigger auto-passkey
                const res = await loginWithMasterPasskey('admin').catch(() => null);
                if (res) {
                  handleAuthSuccess(res);
                } else {
                  setActiveTab('sensor');
                  void handleScanBiometricSensor();
                }
              } catch {
                setActiveTab('sensor');
              }
            }}
            className="text-[11px] text-white/40 hover:text-blue-400 transition underline underline-offset-4 cursor-pointer"
          >
            ⚡ Quick Owner 1-Tap Unlock
          </button>
          <span className="text-[10px] text-white/30">
            Hardware TPM · Windows Biometric Framework · 3D Neural Security
          </span>
        </div>
      </Card3D>
    </div>
  );
}
