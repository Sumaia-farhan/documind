# System specification (summary)

The full specification is *DocuMind – System Specification (MVP v1.0)*. Key points:

- **Product:** multi-tenant workspaces with folders, collections, documents, role-based sharing,
  PDF/DOCX/TXT ingestion, version history, hybrid search and five AI workflows
  (assistant, research, summarization, comparison, extraction).
- **Roles:** owner (manage everything), editor (manage folders/collections, own or granted docs),
  viewer (read, search, read-only AI).
- **Boundaries:** local MongoDB, no Docker, no Atlas, no custom ML; OpenRouter for hosted
  embeddings/LLMs; files on private disk; no OCR, public sharing or web research.
- **Limits:** 20 MB/file, 100 docs and 2,000 active chunks per workspace, query ≤ 1,000 chars,
  ≤ 20 results, ≤ 8 evidence chunks, ≤ 6,000 context tokens.
- **Grounding:** answers cite S1…Sn evidence labels mapped to document/revision/chunk/locator;
  abstain when evidence is insufficient.

Delivery is split into three phases — see [ROADMAP.md](../ROADMAP.md).
