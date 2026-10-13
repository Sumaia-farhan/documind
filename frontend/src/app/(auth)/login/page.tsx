"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { loginSchema, type LoginInput } from "@/features/auth";
import { ApiError } from "@/lib/api-client";
import { safeNext } from "@/lib/safe-next";
import { useAuth } from "@/providers/auth-provider";

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<LoginInput>({ resolver: zodResolver(loginSchema) });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await login(values);
      router.push(next);
    } catch (e) {
      setFormError(e instanceof ApiError ? e.message : "Could not sign in. Try again.");
    }
  });

  return (
    <Card>
      <h1 className="mb-4 text-lg font-semibold">Sign in</h1>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Field label="Email" type="email" autoComplete="email" {...register("email")} error={formState.errors.email?.message} />
        <Field label="Password" type="password" autoComplete="current-password" {...register("password")} error={formState.errors.password?.message} />
        {formError && <p role="alert" className="text-sm text-red-600">{formError}</p>}
        <Button type="submit" disabled={formState.isSubmitting} className="w-full">
          {formState.isSubmitting ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-600">
        No account? <Link href="/register" className="text-indigo-600 hover:underline">Create one</Link>
      </p>
    </Card>
  );
}
