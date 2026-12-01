"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { checkPassword, createSessionCookieValue, SESSION_COOKIE } from "@/lib/auth";

export async function signIn(formData: FormData) {
  const password = String(formData.get("password") ?? "");

  if (!checkPassword(password)) {
    redirect(`/login?error=${encodeURIComponent("Incorrect password.")}`);
  }

  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, createSessionCookieValue(), {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 60 * 60 * 24 * 7, // 7 days
  });

  redirect("/overview");
}

export async function signOut() {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
  redirect("/login");
}
