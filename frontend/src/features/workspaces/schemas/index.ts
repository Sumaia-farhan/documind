import { z } from "zod";

export const workspaceSchema = z.object({
  name: z.string().trim().min(1, "Enter a name").max(80),
});

export type WorkspaceInput = z.infer<typeof workspaceSchema>;
