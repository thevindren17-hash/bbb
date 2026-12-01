import { createHmac, timingSafeEqual } from "crypto";

// Minimal single-admin session auth, replacing Supabase Auth. No user table,
// no sign-up - just one shared ADMIN_PASSWORD (store it in Secret Manager in
// production). The session cookie is a signed token so it can't be forged
// without SESSION_SECRET; there's no server-side session store to check.
//
// This is meant to be temporary: once this app is deployed to Cloud Run,
// put Identity-Aware Proxy (IAP) in front of it for real Google-account
// sign-in, and this cookie check becomes redundant.

export const SESSION_COOKIE = "smg_session";
const SESSION_VALUE = "authenticated";

function getSecret(): string {
  const secret = process.env.SESSION_SECRET;
  if (!secret) {
    throw new Error("SESSION_SECRET is not configured on the server.");
  }
  return secret;
}

function sign(value: string): string {
  return createHmac("sha256", getSecret()).update(value).digest("hex");
}

export function checkPassword(password: string): boolean {
  const expected = process.env.ADMIN_PASSWORD;
  if (!expected) return false;
  const a = Buffer.from(password);
  const b = Buffer.from(expected);
  if (a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}

export function createSessionCookieValue(): string {
  return `${SESSION_VALUE}.${sign(SESSION_VALUE)}`;
}

export function isValidSessionCookie(cookieValue: string | undefined): boolean {
  if (!cookieValue) return false;
  const [value, signature] = cookieValue.split(".");
  if (!value || !signature) return false;
  const expectedSignature = sign(value);
  const a = Buffer.from(signature);
  const b = Buffer.from(expectedSignature);
  if (a.length !== b.length) return false;
  return value === SESSION_VALUE && timingSafeEqual(a, b);
}
