# Research record v1.8

This archive is the local research record through the Alpha 0.4 resource characterization, commit `e0ed87e992ad822ec1e3fd991df660c2f337942f`. It is a transfer package. It is not a claim of general intelligence, general semantic understanding, a biological mechanism, autonomous discovery, scalability, or an accepted architecture.

v1.7 remains the previous archive and is not rebuilt. Its GitHub release is `v1.7` on commit `6710fb9a9c3d6e57bf0dc06af4973d0e3303ef0a`. Its digest is `d1bde5d1932dc3fa8a8d6be6227399b06a925643d1c35084f78caa360fa1a99f`. This archive adds the profiling harness, the raw measurement tables, and the resource review. It does not change the Alpha 0.4 store, projection, or fixture. It does not change E266 through E274.

The archive SHA-256 is written beside the zip. It is not inserted into this file.

## What this version adds

- An isolated profiling harness for the actual store, the actual projection, and the existing controller path.
- Deterministic workloads at 56, 560, 5,600, and 56,000 records. One series adds unrelated identities. The other lengthens the correction history of one property.
- Raw rows in `benchmarks/alpha_0_4/measurements.csv` and the machine inventory in `benchmarks/alpha_0_4/hardware.csv`.
- `docs/ALPHA_0_4_RESOURCE_REVIEW.md`, which separates measured times from estimates.

On this machine, record retrieval stayed at a few hundred nanoseconds through 56,000 records. Current-state derivation stayed near 31 ms when the identity count stayed at 13, and one derivation took 66.4 s when the same record count carried 13,999 identities. A controller execution on an already projected view stayed under half a millisecond. These figures describe this implementation on this machine. They are not a claim that Alpha is suitable for a larger deployment.

## What this version does not do

- It does not register E275, draw a seed stream, or write an official experiment result.
- It does not change store, projection, or controller semantics, and it does not introduce an optimization.
- It does not add persistent storage, adaptive replanning, grammar expansion, or a CognitiveRuntime installation.
- It does not change the Alpha 0.3 specification, the architecture review, or the Alpha 0.4 specification.
- It does not rebuild v1.7 or any earlier archive.
- It does not upload a Zenodo deposit or claim a DOI.
- A 56-record row is a fixture measurement. It is not a scalability result.
