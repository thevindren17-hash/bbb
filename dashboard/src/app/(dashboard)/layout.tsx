import { Sidebar } from "./sidebar";

// Every page here queries Cloud SQL at request time and depends on the
// session cookie - there's no valid "static" version of these pages.
// Without this, Next prerenders them at build time (inside `docker build`,
// where no .env secrets are available), baking in a permanent
// "Cloud SQL is not configured" snapshot that `docker run --env-file`
// can no longer fix.
export const dynamic = "force-dynamic";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1">
      <Sidebar />
      <main className="min-w-0 flex-1 overflow-x-auto bg-background p-8">
        <div className="mx-auto max-w-5xl">{children}</div>
      </main>
    </div>
  );
}
