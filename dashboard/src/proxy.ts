import { NextResponse, type NextRequest } from "next/server";

import { SESSION_COOKIE, verifySessionCookie } from "@/lib/auth";

const PROTECTED_PREFIXES = ["/overview", "/documents", "/analytics", "/settings", "/usage", "/evals"];

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some((prefix) => pathname.startsWith(prefix));

  if (isProtected) {
    const session = await verifySessionCookie(request.cookies.get(SESSION_COOKIE)?.value);
    if (!session) {
      const url = request.nextUrl.clone();
      url.pathname = "/login";
      return NextResponse.redirect(url);
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
