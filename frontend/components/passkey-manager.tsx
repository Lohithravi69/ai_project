'use client';

import { useEffect, useState } from 'react';
import {
  deletePasskey,
  fetchPasskeyRegisterOptions,
  fetchPasskeys,
  PasskeyCredential,
  setMasterPasskey,
  verifyPasskeyRegister,
} from '../lib/api';
import { createPasskeyCredential, isPlatformAuthenticatorAvailable } from '../lib/webauthn';
import { Button } from './ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/card';
import { Input } from './ui/input';
import { Badge } from './ui/badge';

export function PasskeyManager() {
  const [passkeys, setPasskeys] = useState<PasskeyCredential[]>([]);
  const [loading, setLoading] = useState(true);
  const [registering, setRegistering] = useState(false);
  const [deviceName, setDeviceName] = useState('Windows Biometric Sensor (This PC)');
  const [masterPin, setMasterPin] = useState('');
  const [pinStatus, setPinStatus] = useState('');
  const [pinLoading, setPinLoading] = useState(false);
  const [error, setError] = useState('');
  const [hasPlatformAuth, setHasPlatformAuth] = useState(false);

  async function loadCredentials() {
    setLoading(true);
    try {
      const list = await fetchPasskeys().catch(() => []);
      setPasskeys(list);
    } catch {
      // Ignored if not authed
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCredentials();
    isPlatformAuthenticatorAvailable().then(setHasPlatformAuth).catch(() => null);
  }, []);

  async function handleRegisterPasskey() {
    setError('');
    setRegistering(true);
    try {
      const { options, session_id } = await fetchPasskeyRegisterOptions(deviceName);
      const credential = await createPasskeyCredential(options);
      await verifyPasskeyRegister(session_id, credential, deviceName);
      await loadCredentials();
    } catch (err: any) {
      setError(err?.message || 'Failed to pair biometric sensor.');
    } finally {
      setRegistering(false);
    }
  }

  async function handleDeletePasskey(credentialId: string) {
    try {
      await deletePasskey(credentialId);
      setPasskeys((prev) => prev.filter((p) => p.credential_id !== credentialId));
    } catch (err: any) {
      setError(err?.message || 'Failed to remove biometric device.');
    }
  }

  async function handleSetMasterPin(e: React.FormEvent) {
    e.preventDefault();
    if (!masterPin.trim() || masterPin.length < 4) {
      setPinStatus('PIN/Passcode must be at least 4 characters');
      return;
    }
    setPinLoading(true);
    setPinStatus('');
    try {
      await setMasterPasskey(masterPin);
      setPinStatus('Master PIN updated successfully!');
      setMasterPin('');
    } catch (err: any) {
      setPinStatus(err?.message || 'Failed to update PIN.');
    } finally {
      setPinLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Hardware Biometric Sensors & Passkeys Card */}
      <Card className="border-white/10 bg-black/40 backdrop-blur-xl">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-lg text-white">
                <span>👆</span> Hardware Biometric Sensors & Passkeys
              </CardTitle>
              <CardDescription>
                Physical fingerprint sensors, Windows Hello biometric readers, and hardware security keys.
              </CardDescription>
            </div>
            {hasPlatformAuth && (
              <Badge variant="outline" className="border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
                Biometric Sensor Ready
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400">
              {error}
            </div>
          )}

          <div className="flex flex-col gap-3 sm:flex-row">
            <Input
              placeholder="Device name (e.g. Laptop Fingerprint Sensor)"
              value={deviceName}
              onChange={(e) => setDeviceName(e.target.value)}
              className="bg-white/5"
            />
            <Button
              onClick={() => void handleRegisterPasskey()}
              disabled={registering}
              className="shrink-0 bg-blue-600 hover:bg-blue-500"
            >
              {registering ? 'Scanning Physical Sensor…' : '＋ Pair Biometric Sensor'}
            </Button>
          </div>

          <div className="pt-2">
            {loading ? (
              <div className="py-4 text-center text-sm text-white/40">Loading sensors…</div>
            ) : passkeys.length === 0 ? (
              <div className="rounded-lg border border-white/5 bg-white/[0.02] p-4 text-center text-sm text-white/40">
                No biometric sensors paired yet. Click "Pair Biometric Sensor" to scan your physical reader.
              </div>
            ) : (
              <div className="space-y-2">
                {passkeys.map((cred) => (
                  <div
                    key={cred.id}
                    className="flex items-center justify-between rounded-lg border border-white/10 bg-white/[0.03] p-3 text-sm"
                  >
                    <div className="flex items-center gap-3">
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-500/10 text-blue-400">
                        👆
                      </div>
                      <div>
                        <div className="font-medium text-white">{cred.device_name}</div>
                        <div className="text-xs text-white/40">
                          Paired: {cred.created_at ? new Date(cred.created_at).toLocaleDateString() : 'Active'}
                          {cred.last_used_at && ` · Last verified: ${new Date(cred.last_used_at).toLocaleDateString()}`}
                        </div>
                      </div>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void handleDeletePasskey(cred.credential_id)}
                      className="border-red-500/30 text-red-400 hover:bg-red-500/10"
                    >
                      Revoke
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Master Backup PIN Card */}
      <Card className="border-white/10 bg-black/40 backdrop-blur-xl">
        <CardHeader>
          <CardTitle className="text-lg text-white">🔐 Master Backup PIN</CardTitle>
          <CardDescription>
            Personal fallback passcode for terminal access or when biometric sensors are unavailable.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleSetMasterPin(e)} className="flex flex-col gap-3 sm:flex-row">
            <Input
              type="password"
              placeholder="Enter new Master PIN or Passcode"
              value={masterPin}
              onChange={(e) => setMasterPin(e.target.value)}
              className="bg-white/5"
            />
            <Button type="submit" disabled={pinLoading || !masterPin.trim()} variant="outline">
              {pinLoading ? 'Saving…' : 'Update Master PIN'}
            </Button>
          </form>
          {pinStatus && (
            <p className={`mt-2 text-xs ${pinStatus.includes('success') ? 'text-emerald-400' : 'text-amber-400'}`}>
              {pinStatus}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
