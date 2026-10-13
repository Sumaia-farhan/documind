import { describe, expect, it } from "vitest";
import { describeLocator, sourceHref } from "../src/lib/locator";
import { safeNext } from "../src/lib/safe-next";

describe("safeNext", () => {
  it("keeps same-site paths", () => expect(safeNext("/invite/abc")).toBe("/invite/abc"));
  it.each([null, "", "//evil.com", "/\\evil.com", "https://evil.com", "javascript:alert(1)"])("rejects %s", (v) =>
    expect(safeNext(v)).toBe("/dashboard"));
});

describe("locators", () => {
  it("describes pages, lines and blocks honestly", () => {
    expect(describeLocator({ kind: "page", start: 3, end: 3 })).toBe("page 3");
    expect(describeLocator({ kind: "line", start: 4, end: 9 })).toBe("lines 4–9");
    expect(describeLocator({ kind: "paragraph", start: 2, end: 2 })).toBe("block 2");
  });
  it("links PDFs to the page", () => {
    const href = sourceHref({ documentId: "d", revisionId: "r", chunkId: "c", locator: { kind: "page", start: 5, end: 6 } });
    expect(href).toBe("/documents/d?rev=r&chunk=c&page=5");
  });
});
