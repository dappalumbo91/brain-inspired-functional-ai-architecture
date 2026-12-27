# Release manifest — research record v1.8

This manifest is written before the zip is created, so it is a member of `Brain_Inspired_Research_Record_v1.8.zip`. The archive SHA-256 is not known until the zip is closed. It is written beside the zip and is not inserted back into this file, into `docs/RELEASE_NOTES_v1.8.md`, or into the release index that this zip contains.

The GitHub release target is commit `e0ed87e992ad822ec1e3fd991df660c2f337942f`. The zip is that repository tree, plus this manifest, `docs/RELEASE_NOTES_v1.8.md`, `packaging/make_research_record_v18.py`, and the generated `SHA256SUMS.txt`.

## Included

- Alpha 0.4 resource characterization: profiling harness, hardware inventory, raw measurement table, and resource review.
- Alpha 0.4 environmental store, projection, integration fixture, and their tests. Those sources are unchanged from v1.7.
- Alpha 0.3 specification, implementation, tests, and architecture review.
- Alpha 0.4 environmental-store specification.
- Experiment records E225 through E274. E225 and E228 are the redacted export copies inside the zip. The disk originals are unchanged.
- Decision log through D-062. Those entries are not rewritten with a v1.8 digest.
- Release notes and manifests through v1.8, and `docs/RELEASE_INDEX.md` as it stood at the characterization commit. That index records the v1.7 digest. It does not record the v1.8 digest. Earlier zip files are not nested inside this archive.
- `LICENSE`, `NOTICE`, `LICENSING.md`, and `paper/LICENSE`.

## Excluded

- `.venv`, caches, `.git`, raw data, logs, host inventory, and experiment output dumps.
- TeX intermediate files.
- Closed archives v0.1 through v1.7.
- Any Zenodo token, personal access token, or private machine path.

## Audit

- The packager refuses members that contain a private home-path needle or a recognized token pattern.
- No new third-party biological dataset is added. Restricted workbooks and recordings stay out of the archive.
- Original project software remains Apache-2.0. Original manuscript text, figures, and explanatory prose remain CC BY 4.0. Archives v0.1 through v1.0 are not rebuilt.
- The characterization is an engineering profile. It is not an official experiment and it does not register E275.
- No Zenodo deposit and no DOI.

## Pins

- Characterization commit `e0ed87e992ad822ec1e3fd991df660c2f337942f`.
- Harness SHA-256 `f625736be969431a298d11c960a9fd20358d8b6aed93c7e7634a05ace28cc357`.
- Measurement table SHA-256 `15ec4a20a02e3732b57518955920d495a3367e6e192dfd649681275ba62891b4`.
- Hardware inventory SHA-256 `b88f0a63ad314456dc1642672bc2268be5b3e1f1e6db34efb03b3092c25abab0`.
- Resource review SHA-256 `c2999dd8a32823557438ba748469823eec397d1672dbaed5ca369556118b9caf`.
- Harness readme SHA-256 `060d5c9ad0472c06b92430d88931be90f5feb4b7866209f53bf121a76c2fa91a`.
- PR3 commit `6710fb9a9c3d6e57bf0dc06af4973d0e3303ef0a`. Store, projection, and fixture bytes are unchanged.
- Store SHA-256 `5c0b84cf7d65e45c1fc63c878998f4e0e6168b0cae7ab4650c9918387e8573f5`.
- Projection SHA-256 `f822ec131d70656949c618c24c3792f82da36ec24af3b1e3ff5424b29d4ee23a`. Package init SHA-256 `a178706798bdadcad5e0435520086f3a0ab82763495ef4c057010c25319296b8`.
- Fixture SHA-256 `a9e034d8bb92a18b7ac1ba66b2b2777b9b13a55a9d63086c7cc6335c48ec397e`.
- Alpha 0.4 specification SHA-256 `e62d5a78ac705681e9151121a27ee8731db784f6e5a8fe8135c3bfd16704df44`. Unchanged.
- Alpha 0.3 architecture review SHA-256 `69577628d2166313903612ab7d5ed3ee30fc9a3831b5c49c3d07c813f9f5f2d0`. Unchanged.
- Alpha 0.3 specification SHA-256 `65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238`. Unchanged.
- E274 result SHA-256 `d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af`. Unchanged.
- E273 result SHA-256 `ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5`. Unchanged.
- v1.7 archive SHA-256 `d1bde5d1932dc3fa8a8d6be6227399b06a925643d1c35084f78caa360fa1a99f`. Unchanged. This manifest records it. The v1.7 archive is not rebuilt.
- v1.6 archive SHA-256 `5531b23c426ba92962d7e6ddda8d8caf947a5a90ffe7425b4477eea81c21cde2`. Unchanged.

The public repository is https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture. Release `v1.7` is the previous archive. This manifest does not assign a DOI.
