"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { register as registerRequest, registerSchema, type RegisterInput } from "@/features/auth";
import { ApiError } from "@/lib/api-client";
import { useAuth } from "@/providers/auth-provider";

export default function RegisterPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<RegisterInput>({ resolver: zodResolver(registerSchema) });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await registerRequest(values);
      await login({ email: values.email, password: values.password });
      router.push("/workspaces");
    } catch (e) {
      setFormError(e instanceof ApiError ? e.message : "Could not create the account. Try again.");
    }
  });

  return (
    <Card>
      <h1 className="mb-4 text-lg font-semibold">Create your account</h1>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <Field label="Full name" autoComplete="name" {...register("fullName")} error={formState.errors.fullName?.message} />
        <Field label="Email" type="email" autoComplete="email" {...register("email")} error={formState.errors.email?.message} />
        <Field label="Password" type="password" autoComplete="new-password" {...register("password")} error={formState.errors.password?.message} />
        {formError && <p role="alert" className="text-sm text-red-600">{formError}</p>}
        <Button type="submit" disabled={formState.isSubmitting} className="w-full">
          {formState.isSubmitting ? "Creating…" : "Create account"}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-600">
        Have an account? <Link href="/login" className="text-indigo-600 hover:underline">Sign in</Link>
      </p>
    </Card>
  );
}
