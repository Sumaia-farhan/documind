"use client";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto max-w-md p-10 text-center">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <button onClick={reset} className="mt-4 text-indigo-600 hover:underline">
        Try again
      </button>
    </main>
  );
}
