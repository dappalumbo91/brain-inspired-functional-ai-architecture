# Research record v1.9

This archive is the local research record through Alpha 0.4 indexed environmental memory, commit `0e23d92a0c93ce54ac49004bc94f435a0f5ae9e7`. It is a transfer package. It is not a claim of general intelligence, general semantic understanding, a biological mechanism, autonomous discovery, scalability, or an accepted architecture.

v1.8 remains the previous archive and is not rebuilt. Its GitHub release is `v1.8` on commit `e0ed87e992ad822ec1e3fd991df660c2f337942f`. Its digest is `0aaff231b4a3a2436f52de7c391f08c8792c142206341bf7868cd328a3e62cf1`. This archive adds identity indexes, remembered entity admission, one derived state per log version, the optimization report, and the new measurement tables. It does not change E266 through E274. It does not change the published v1.8 measurement tables or the v1.8 resource review.

The archive SHA-256 is written beside the zip. It is not inserted into this file.

## What this version adds

- Identity indexes on the append-only environmental log, and entity admission that does not rescan that log.
- One derived current state for the latest log version, shared by projections of that version. Historical prefixes are derived from the prefix and are not read from that cache.
- `verify_indexes`, which rebuilds the indexes from the canonical log.
- `docs/ALPHA_0_4_RESOURCE_OPTIMIZATION.md`.
- `benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py`, `measurements_pr4.csv`, and `hardware_pr4.csv`.

On this machine, one paired run of the unmodified v1.8 store derived 56,000 unrelated records in 74.026 seconds. That sample has no percentile. The indexed store's median over 10 samples was 94.709 ms, with p95 128.880 ms. A second projection at the same log version reused the derived state. The original 0.5 kilogram record stays addressable. These figures describe this implementation on this machine. They are not a claim that Alpha is suitable for a larger deployment.

## What this version does not do

- It does not register E275, draw a seed stream, or write an official experiment result.
- It does not add persistent storage, adaptive replanning, grammar expansion, or a CognitiveRuntime installation.
- It does not change the Alpha 0.3 specification, the architecture review, or the Alpha 0.4 specification.
- It does not rewrite the v1.8 resource review or the v1.8 measurement tables.
- It does not rebuild v1.8 or any earlier archive.
- It does not upload a Zenodo deposit or claim a DOI.
- A 56-record row is a fixture measurement. It is not a scalability result.
