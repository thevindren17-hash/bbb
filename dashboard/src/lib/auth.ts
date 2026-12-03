import { getApps, initializeApp } from "firebase-admin/app";
import { getAuth, type DecodedIdToken } from "firebase-admin/auth";

// Google sign-in via Identity Platform, replacing the single shared-password
// scheme. No service account key file needed - initializeApp() with no
// explicit credentials uses Application Default Credentials automatically,
// same as everything else in this project (Cloud Run's own service account
// in production, the logged-in gcloud user in Cloud Shell/local dev).

export const SESSION_COOKIE = "smg_session";
const SESSION_MAX_AGE_MS = 1000 * 60 * 60 * 24 * 7; // 7 days

function getAdminApp() {
  const apps = getApps();
  return apps.length ? apps[0] : initializeApp();
}

function getAllowedEmails(): string[] {
  return (process.env.ALLOWED_ADMIN_EMAILS ?? "")
    .split(",")
    .map((e) => e.trim().toLowerCase())
    .filter(Boolean);
}

export function isAuthorizedEmail(email: string | undefined): boolean {
  if (!email) return false;
  const allowed = getAllowedEmails();
  // If nobody configured an allowlist yet, fail closed - an empty list
  // must never mean "everyone with a Google account is let in."
  if (allowed.length === 0) return false;
  return allowed.includes(email.toLowerCase());
}

// Verifies the Google ID token from the client's just-completed sign-in,
// checks it against the admin email allowlist, and mints a long-lived
// session cookie (Identity Platform's own mechanism - not our own signing
// scheme) for the httpOnly cookie proxy.ts and pages check.
export async function createSessionCookie(idToken: string): Promise<string> {
  const auth = getAuth(getAdminApp());
  const decoded = await auth.verifyIdToken(idToken);
  if (!isAuthorizedEmail(decoded.email)) {
    throw new Error("This Google account is not authorized for this dashboard.");
  }
  return auth.createSessionCookie(idToken, { expiresIn: SESSION_MAX_AGE_MS });
}

export async function verifySessionCookie(
  cookieValue: string | undefined
): Promise<DecodedIdToken | null> {
  if (!cookieValue) return null;
  try {
    const auth = getAuth(getAdminApp());
    const decoded = await auth.verifySessionCookie(cookieValue, true);
    if (!isAuthorizedEmail(decoded.email)) return null;
    return decoded;
  } catch {
    return null;
  }
}
