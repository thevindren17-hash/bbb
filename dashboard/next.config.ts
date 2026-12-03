import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // Without this, `next dev` silently blocks cross-origin requests from
  // Cloud Shell's proxied Web Preview domain (a different random
  // subdomain each session) - not just its HMR websocket, but page
  // hydration itself, leaving every button on the page dead with no
  // visible error. `**.` matches any depth of subdomain, so this survives
  // every future Cloud Shell session without needing to be updated.
  allowedDevOrigins: ["**.cloudshell.dev"],
  // This is an internal, auth-gated admin tool — every page depends on the
  // session, so Cache Components' static-shell/Suspense model (built for
  // public, partially-static pages) just adds ceremony here. Plain dynamic
  // rendering (the pre-16 default) fits better.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
