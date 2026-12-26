# Public-export redaction

Date: 2026-12-26. The original experiment files were not rewritten.

Two frozen JSON files contain Windows paths. A public export parses each file, replaces each sensitive string with `<local-path-redacted>`, and serializes the result with two-space indentation. Other values are kept. The transformation changes the file hash even where a string was not a path, because the serialization is normalized.

| File | Original SHA-256 | Redacted SHA-256 | Strings replaced |
|---|---|---|---|
| `experiments/E225/result.json` | `a6b207bb961f473e8095f0d8b16973204db021a914796fa6461ade7323f23be8` | `39f1f683ed20d32630bbd9b21c09a0f87f92020b1a9b2f193cba40e5f8fc4b23` | 2 |
| `experiments/E228/workbook_audit.json` | `ac64bccc3dbbbcb8a016c60effe31a2f8befc6f9888b7a3f9a8e46f85cc2c691` | `907c9d5347cffa8000a7a95a402789565e5a443aa24d47e52d25fe9f0ced0b75` | 1 |

The redacted bytes are in `packaging/public_export/` at the same relative paths. v0.4 stores those bytes at the historical experiment paths. The files on disk at `experiments/E225/result.json` and `experiments/E228/workbook_audit.json` remain the originals.
