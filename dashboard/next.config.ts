import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // This is an internal, auth-gated admin tool — every page depends on the
  // session, so Cache Components' static-shell/Suspense model (built for
  // public, partially-static pages) just adds ceremony here. Plain dynamic
  // rendering (the pre-16 default) fits better.
  // @google-cloud/cloud-sql-connector uses Node-specific dynamic requires
  // (cert handling, a `stream`-based socket factory) that Next's bundler
  // mangles unless the package is excluded from bundling entirely.
  serverExternalPackages: ["@google-cloud/cloud-sql-connector"],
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
