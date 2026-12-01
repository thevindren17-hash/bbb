import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { isValidSessionCookie, SESSION_COOKIE } from "@/lib/auth";

export default async function Home() {
  const cookieStore = await cookies();
  const authed = isValidSessionCookie(cookieStore.get(SESSION_COOKIE)?.value);
  redirect(authed ? "/overview" : "/login");
}
