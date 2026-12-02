import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // NOTE: deliberately NOT using output: "standalone". Its automatic
  // dependency file-tracing silently produced an incomplete copy of
  // @google-cloud/cloud-sql-connector (present in dev/`next build`'s own
  // type-check, but the connector fell back to a broken plain host:port
  // TCP connect at runtime in the traced output) - see Dockerfile, which
  // ships the full node_modules instead and runs `next start`.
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
