# Release manifest — research record v1.7

This manifest is written before the zip is created, so it is a member of `Brain_Inspired_Research_Record_v1.7.zip`. The archive SHA-256 is not known until the zip is closed. It is written beside the zip and is not inserted back into this file, into `docs/RELEASE_NOTES_v1.7.md`, or into the release index that this zip contains.

The GitHub release target is commit `6710fb9a9c3d6e57bf0dc06af4973d0e3303ef0a`. The zip is that repository tree, plus this manifest, `docs/RELEASE_NOTES_v1.7.md`, `packaging/make_research_record_v17.py`, and the generated `SHA256SUMS.txt`.

## Included

- Alpha 0.4 environmental store, projection, integration fixture, and their tests.
- Alpha 0.3 specification, implementation, tests, and architecture review.
- Alpha 0.4 environmental-store specification.
- Experiment records E225 through E274. E225 and E228 are the redacted export copies inside the zip. The disk originals are unchanged.
- Decision log through D-062. Those entries are not rewritten with a v1.7 digest.
- Release notes and manifests through v1.7, and `docs/RELEASE_INDEX.md`. Earlier zip files are not nested inside this archive.
- `LICENSE`, `NOTICE`, `LICENSING.md`, and `paper/LICENSE`.

## Excluded

- `.venv`, caches, `.git`, raw data, logs, host inventory, and experiment output dumps.
- TeX intermediate files.
- Closed archives v0.1 through v1.6.
- Any Zenodo token, personal access token, or private machine path.

## Audit

- The packager refuses members that contain a private home-path needle or a recognized token pattern.
- No new third-party biological dataset is added. Restricted workbooks and recordings stay out of the archive.
- Original project software remains Apache-2.0. Original manuscript text, figures, and explanatory prose remain CC BY 4.0. Archives v0.1 through v1.0 are not rebuilt.
- No Zenodo deposit and no DOI.

## Pins

- PR3 commit `6710fb9a9c3d6e57bf0dc06af4973d0e3303ef0a`. Projected views run through the existing controller. The stored summation procedure is unchanged. The accommodation map stays predefined.
- Store SHA-256 `5c0b84cf7d65e45c1fc63c878998f4e0e6168b0cae7ab4650c9918387e8573f5`. Same bytes as commit `fd7a894d74bf413e36f1a3dff6e30b66f471f210`.
- Projection SHA-256 `f822ec131d70656949c618c24c3792f82da36ec24af3b1e3ff5424b29d4ee23a`. Package init SHA-256 `a178706798bdadcad5e0435520086f3a0ab82763495ef4c057010c25319296b8`. Same bytes as commit `92aac9e3357568e04285a45f018b0187d592f00a`.
- Fixture SHA-256 `a9e034d8bb92a18b7ac1ba66b2b2777b9b13a55a9d63086c7cc6335c48ec397e`.
- Alpha 0.4 specification SHA-256 `e62d5a78ac705681e9151121a27ee8731db784f6e5a8fe8135c3bfd16704df44`. Unchanged.
- Alpha 0.3 architecture review SHA-256 `69577628d2166313903612ab7d5ed3ee30fc9a3831b5c49c3d07c813f9f5f2d0`. Unchanged.
- Alpha 0.3 specification SHA-256 `65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238`. Unchanged.
- E274 result SHA-256 `d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af`. Unchanged.
- E273 result SHA-256 `ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5`. Unchanged.
- E272 result SHA-256 `85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123`. Unchanged.
- E271 result SHA-256 `a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab`. Unchanged.
- E270 result SHA-256 `ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb`. Unchanged.
- E269 result SHA-256 `c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b`. Unchanged.
- E268 result SHA-256 `c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e`. Unchanged.
- E267 result SHA-256 `1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8`. Unchanged.
- E266 result SHA-256 `68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675`. Unchanged.
- E265 result SHA-256 `4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95`. Unchanged.
- E264 result SHA-256 `0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38`. Unchanged.
- v1.6 archive SHA-256 `5531b23c426ba92962d7e6ddda8d8caf947a5a90ffe7425b4477eea81c21cde2`. Unchanged. The release index inside this zip still points at the sibling sidecar for that digest. This manifest records it. The v1.6 archive is not rebuilt.

The public repository is https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture. Release `v1.6` is the previous archive. This manifest does not assign a DOI.
