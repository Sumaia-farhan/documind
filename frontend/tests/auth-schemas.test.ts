import { describe, expect, it } from "vitest";
import { loginSchema, registerSchema } from "../src/features/auth/schemas";
import { workspaceSchema } from "../src/features/workspaces/schemas";

describe("auth schemas", () => {
  it("accepts a valid registration and trims fields", () => {
    const parsed = registerSchema.parse({ fullName: "  Sumaia ", email: " a@documind.dev ", password: "longenough" });
    expect(parsed.fullName).toBe("Sumaia");
    expect(parsed.email).toBe("a@documind.dev");
  });

  it("rejects short passwords and bad emails", () => {
    const result = registerSchema.safeParse({ fullName: "A", email: "nope", password: "short" });
    expect(result.success).toBe(false);
    if (!result.success) {
      const fields = result.error.issues.map((i) => i.path[0]);
      expect(fields).toEqual(expect.arrayContaining(["email", "password"]));
    }
  });

  it("requires a password to log in", () => {
    expect(loginSchema.safeParse({ email: "a@documind.dev", password: "" }).success).toBe(false);
  });
});

describe("workspace schema", () => {
  it("rejects blank names", () => {
    expect(workspaceSchema.safeParse({ name: "   " }).success).toBe(false);
  });
});
