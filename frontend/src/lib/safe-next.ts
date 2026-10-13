/** Only same-site paths: never "//evil.com", "/\\evil.com" or absolute URLs (open-redirect guard). */
export function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\") ? next : "/dashboard";
}
