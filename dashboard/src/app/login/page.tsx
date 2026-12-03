"use client";

import { getRedirectResult, signInWithRedirect } from "firebase/auth";
import { Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getFirebaseAuth, googleProvider } from "@/lib/firebaseClient";

export default function LoginPage() {
  const router = useRouter();
  const [status, setStatus] = useState<"idle" | "signing-in" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState("");

  // Popup-based sign-in gets silently blocked inside sandboxed iframes
  // (e.g. Cloud Shell's Web Preview) with no catchable error - redirect-based
  // sign-in is a plain page navigation instead, which works there too. This
  // runs on page load to pick up the result after Google redirects back.
  useEffect(() => {
    async function handleRedirectResult() {
      try {
        const auth = getFirebaseAuth();
        const result = await getRedirectResult(auth);
        if (!result) return;

        setStatus("signing-in");
        const idToken = await result.user.getIdToken();

        const response = await fetch("/api/auth/session", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ idToken }),
        });

        if (!response.ok) {
          const body = await response.json().catch(() => ({ error: "Sign-in failed." }));
          throw new Error(body.error ?? "Sign-in failed.");
        }

        router.push("/overview");
        router.refresh();
      } catch (err) {
        setStatus("error");
        setErrorMessage(err instanceof Error ? err.message : "Sign-in failed.");
      }
    }
    handleRedirectResult();
  }, [router]);

  async function handleSignIn() {
    setStatus("signing-in");
    setErrorMessage("");
    const auth = getFirebaseAuth();
    await signInWithRedirect(auth, googleProvider);
  }

  return (
    <div className="flex flex-1 items-center justify-center bg-background p-6">
      <div className="w-full max-w-sm space-y-5 rounded-2xl border border-border bg-surface p-7 shadow-sm">
        <div className="flex flex-col items-center gap-3 text-center">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent text-accent-foreground">
            <Sparkles size={20} />
          </span>
          <div>
            <h1 className="text-base font-semibold">SMG HR Assistant</h1>
            <p className="text-sm text-foreground-muted">Sign in to the admin dashboard</p>
          </div>
        </div>

        {status === "error" && (
          <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {errorMessage}
          </p>
        )}

        <button
          type="button"
          onClick={handleSignIn}
          disabled={status === "signing-in"}
          className="w-full rounded-lg bg-accent px-3 py-2 text-sm font-medium text-accent-foreground transition-colors hover:bg-accent-hover disabled:opacity-50"
        >
          {status === "signing-in" ? "Signing in..." : "Sign in with Google"}
        </button>
      </div>
    </div>
  );
}
