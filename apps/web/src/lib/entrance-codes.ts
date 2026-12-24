/**
 * Entrance codes (B8, ATT-2, MEM-8), shared by the member's phone and the entrance device.
 * The server checks the same format in apps/api/app/modules/attendance/codes.py.
 *
 * Phone code: `G1.<credential id>.<unix seconds>.<signature>`. The phone signs
 * `G1.<credential id>.<unix seconds>` with an ECDSA P-256 key that cannot be exported,
 * so the device can check it offline with the public key alone and can forge nothing.
 * Printed card: `C1.<128 random bits>`; the device keeps only its SHA-256 hash.
 * RFID card (ATT-7): the reader types 8–20 hex digits; it is hashed as `R1.<UPPER>`.
 */

const QR_PATTERN = /^G1\.([0-9a-f]{32})\.(\d{1,12})\.([A-Za-z0-9_-]{86})$/;
const CARD_PATTERN = /^C1\.[A-Za-z0-9_-]{22}$/;
const RFID_PATTERN = /^[0-9A-Fa-f]{8,20}$/;
const ALGORITHM = { name: "ECDSA", namedCurve: "P-256" } as const;
const SIGNING = { name: "ECDSA", hash: "SHA-256" } as const;

export type PhoneCode = {
  kind: "phone";
  credentialId: string;
  madeAtMs: number;
  signedText: string;
  signature: Uint8Array<ArrayBuffer>;
};
export type CardCode = { kind: "card"; text: string };

function toBase64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function fromBase64Url(text: string): Uint8Array<ArrayBuffer> {
  const binary = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

/** What a scanned text is, or null if it is not a Gymee code. */
export function parseCode(raw: string): PhoneCode | CardCode | null {
  const text = raw.trim();
  if (CARD_PATTERN.test(text)) return { kind: "card", text };
  if (RFID_PATTERN.test(text)) return { kind: "card", text: `R1.${text.toUpperCase()}` };
  const match = QR_PATTERN.exec(text);
  if (!match) return null;
  const signature = fromBase64Url(match[3]!);
  if (signature.length !== 64) return null;
  return {
    kind: "phone",
    credentialId: match[1]!,
    madeAtMs: Number(match[2]) * 1000,
    signedText: text.slice(0, text.lastIndexOf(".")),
    signature,
  };
}

/** ATT-2: good for `maxAgeSeconds` either side, so a screenshot soon stops working. */
export function isFresh(madeAtMs: number, nowMs: number, maxAgeSeconds: number): boolean {
  return Math.abs(nowMs - madeAtMs) <= maxAgeSeconds * 1000;
}

export async function verifyPhoneCode(code: PhoneCode, publicKey: string): Promise<boolean> {
  try {
    const key = await crypto.subtle.importKey("raw", fromBase64Url(publicKey), ALGORITHM, false, [
      "verify",
    ]);
    return await crypto.subtle.verify(
      SIGNING,
      key,
      code.signature,
      new TextEncoder().encode(code.signedText),
    );
  } catch {
    return false; // A malformed key is the same as a wrong one: the code is not accepted.
  }
}

export async function cardHash(code: CardCode): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(code.text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** A new key pair for this phone. The private key cannot be exported (B8). */
export async function makePhoneKey(): Promise<{ keys: CryptoKeyPair; publicKey: string }> {
  const keys = await crypto.subtle.generateKey(ALGORITHM, false, ["sign", "verify"]);
  const raw = new Uint8Array(await crypto.subtle.exportKey("raw", keys.publicKey));
  return { keys, publicKey: toBase64Url(raw) };
}

/** The code the phone shows at `atMs` (server-aligned time). */
export async function makePhoneCode(
  credentialId: string,
  privateKey: CryptoKey,
  atMs: number,
): Promise<string> {
  const signedText = `G1.${credentialId.replace(/-/g, "")}.${Math.floor(atMs / 1000)}`;
  const signature = await crypto.subtle.sign(
    SIGNING,
    privateKey,
    new TextEncoder().encode(signedText),
  );
  return `${signedText}.${toBase64Url(new Uint8Array(signature))}`;
}
