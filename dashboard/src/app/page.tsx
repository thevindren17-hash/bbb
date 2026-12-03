import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { SESSION_COOKIE, verifySessionCookie } from "@/lib/auth";

export default async function Home() {
  const cookieStore = await cookies();
  const session = await verifySessionCookie(cookieStore.get(SESSION_COOKIE)?.value);
  redirect(session ? "/overview" : "/login");
}
