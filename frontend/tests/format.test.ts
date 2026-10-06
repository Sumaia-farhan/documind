import { describe, expect, it } from "vitest";
import { folderPath, formatBytes } from "../src/lib/format";

describe("folderPath", () => {
  const folders = [
    { id: "a", name: "Legal", parentId: null },
    { id: "b", name: "Contracts", parentId: "a" },
    { id: "x", name: "Loop1", parentId: "y" },
    { id: "y", name: "Loop2", parentId: "x" },
  ];

  it("joins ancestors from the root", () => {
    expect(folderPath("b", folders)).toBe("Legal / Contracts");
  });

  it("stops on cycles instead of looping forever", () => {
    expect(folderPath("x", folders)).toBe("Loop2 / Loop1");
  });

  it("returns an empty string for unknown folders", () => {
    expect(folderPath("missing", folders)).toBe("");
  });
});

describe("formatBytes", () => {
  it("picks a readable unit", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(3 * 1024 * 1024)).toBe("3.0 MB");
  });
});
