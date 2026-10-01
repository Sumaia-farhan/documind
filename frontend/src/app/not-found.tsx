import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-md p-10 text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link href="/dashboard" className="mt-4 inline-block text-indigo-600 hover:underline">
        Back to dashboard
      </Link>
    </main>
  );
}
