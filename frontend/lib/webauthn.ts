/**
 * Hardware Biometric Sensor & WebAuthn Utilities
 * Seamlessly interfaces with physical fingerprint sensors (Windows Hello / Platform Authenticator)
 * using W3C WebAuthn Level 3.
 */

export function bufferToBase64Url(buffer: ArrayBuffer | Uint8Array): string {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary)
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '');
}

export function base64UrlToBuffer(base64url: string): ArrayBuffer {
  const base64 = base64url.replace(/-/g, '+').replace(/_/g, '/');
  const padLen = (4 - (base64.length % 4)) % 4;
  const padded = base64.padEnd(base64.length + padLen, '=');
  const binary = atob(padded);
  const buffer = new ArrayBuffer(binary.length);
  const bytes = new Uint8Array(buffer);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return buffer;
}

export function isWebAuthnSupported(): boolean {
  return typeof window !== 'undefined' && Boolean(window.PublicKeyCredential);
}

export async function isPlatformAuthenticatorAvailable(): Promise<boolean> {
  if (!isWebAuthnSupported()) return false;
  if (!PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable) return false;
  try {
    return await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
  } catch {
    return false;
  }
}

/**
 * Triggers hardware biometric sensor registration (Windows Hello Fingerprint / PIN / Security Key).
 */
export async function createPasskeyCredential(options: any): Promise<any> {
  if (!isWebAuthnSupported()) {
    throw new Error('Biometric sensors are not supported in this browser environment.');
  }

  const creationOptions: PublicKeyCredentialCreationOptions = {
    rp: options.rp,
    user: {
      ...options.user,
      id: base64UrlToBuffer(options.user.id),
    },
    challenge: base64UrlToBuffer(options.challenge),
    pubKeyCredParams: options.pubKeyCredParams,
    timeout: options.timeout || 60000,
    attestation: options.attestation || 'none',
    authenticatorSelection: options.authenticatorSelection
      ? {
          userVerification: options.authenticatorSelection.userVerification || 'preferred',
          residentKey: options.authenticatorSelection.residentKey || 'preferred',
          requireResidentKey: options.authenticatorSelection.requireResidentKey || false,
        }
      : { userVerification: 'preferred' },
    excludeCredentials:
      Array.isArray(options.excludeCredentials) && options.excludeCredentials.length > 0
        ? options.excludeCredentials.map((cred: any) => ({
            type: cred.type || 'public-key',
            id: base64UrlToBuffer(cred.id),
            transports: cred.transports,
          }))
        : [],
  };

  const credential = (await navigator.credentials.create({
    publicKey: creationOptions,
  })) as PublicKeyCredential | null;

  if (!credential) {
    throw new Error('Biometric sensor scan was cancelled.');
  }

  const response = credential.response as AuthenticatorAttestationResponse;

  return {
    id: credential.id,
    rawId: bufferToBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bufferToBase64Url(response.clientDataJSON),
      attestationObject: bufferToBase64Url(response.attestationObject),
      transports: typeof response.getTransports === 'function' ? response.getTransports() : ['internal'],
      publicKeyAlgorithm: typeof response.getPublicKeyAlgorithm === 'function' ? response.getPublicKeyAlgorithm() : undefined,
    },
    authenticatorAttachment: (credential as any).authenticatorAttachment ?? 'platform',
  };
}

/**
 * Triggers hardware biometric sensor authentication (Windows Hello Fingerprint / PIN).
 */
export async function getPasskeyAssertion(options: any): Promise<any> {
  if (!isWebAuthnSupported()) {
    throw new Error('Biometric sensors are not supported in this browser environment.');
  }

  const requestOptions: PublicKeyCredentialRequestOptions = {
    challenge: base64UrlToBuffer(options.challenge),
    rpId: options.rpId || 'localhost',
    timeout: options.timeout || 60000,
    userVerification: options.userVerification || 'preferred',
    allowCredentials:
      Array.isArray(options.allowCredentials) && options.allowCredentials.length > 0
        ? options.allowCredentials.map((cred: any) => ({
            type: cred.type || 'public-key',
            id: base64UrlToBuffer(cred.id),
            transports: cred.transports,
          }))
        : [],
  };

  const assertion = (await navigator.credentials.get({
    publicKey: requestOptions,
  })) as PublicKeyCredential | null;

  if (!assertion) {
    throw new Error('Biometric sensor scan was cancelled.');
  }

  const response = assertion.response as AuthenticatorAssertionResponse;

  return {
    id: assertion.id,
    rawId: bufferToBase64Url(assertion.rawId),
    type: assertion.type,
    response: {
      clientDataJSON: bufferToBase64Url(response.clientDataJSON),
      authenticatorData: bufferToBase64Url(response.authenticatorData),
      signature: bufferToBase64Url(response.signature),
      userHandle: response.userHandle ? bufferToBase64Url(response.userHandle) : null,
    },
    authenticatorAttachment: (assertion as any).authenticatorAttachment ?? 'platform',
  };
}
