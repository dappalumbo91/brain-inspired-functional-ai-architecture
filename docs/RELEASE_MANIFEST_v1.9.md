# Release manifest — research record v1.9

This manifest is written before the zip is created, so it is a member of `Brain_Inspired_Research_Record_v1.9.zip`. The archive SHA-256 is not known until the zip is closed. It is written beside the zip and is not inserted back into this file, into `docs/RELEASE_NOTES_v1.9.md`, or into the release index that this zip contains.

The GitHub release target is commit `0e23d92a0c93ce54ac49004bc94f435a0f5ae9e7`. The zip is that repository tree, plus this manifest, `docs/RELEASE_NOTES_v1.9.md`, `packaging/make_research_record_v19.py`, and the generated `SHA256SUMS.txt`.

## Included

- Alpha 0.4 indexed environmental memory: store indexes, shared derived state, integrity checks, optimization report, PR4 harness, and raw PR4 measurements.
- The published Alpha 0.4 resource characterization. Its review and its v1.8 measurement tables are unchanged.
- Alpha 0.4 integration fixture and its tests. The fixture source is unchanged from v1.7.
- Alpha 0.3 specification, implementation, tests, and architecture review.
- Alpha 0.4 environmental-store specification.
- Experiment records E225 through E274. E225 and E228 are the redacted export copies inside the zip. The disk originals are unchanged.
- Decision log through D-062. Those entries are not rewritten with a v1.9 digest.
- Release notes and manifests through v1.8, and `docs/RELEASE_INDEX.md` as it stood at the PR4 commit. That index records the v1.8 digest. It does not record the v1.9 digest. Earlier zip files are not nested inside this archive.
- `LICENSE`, `NOTICE`, `LICENSING.md`, and `paper/LICENSE`.

## Excluded

- `.venv`, caches, `.git`, raw data, logs, host inventory, and experiment output dumps.
- TeX intermediate files.
- Closed archives v0.1 through v1.8.
- Any Zenodo token, personal access token, or private machine path.

## Audit

- The packager refuses members that contain a private home-path needle or a recognized token pattern.
- No new third-party biological dataset is added. Restricted workbooks and recordings stay out of the archive.
- Original project software remains Apache-2.0. Original manuscript text, figures, and explanatory prose remain CC BY 4.0. Archives v0.1 through v1.0 are not rebuilt.
- The optimization is an engineering change. It is not an official experiment and it does not register E275.
- No Zenodo deposit and no DOI.

## Pins

- PR4 commit `0e23d92a0c93ce54ac49004bc94f435a0f5ae9e7`.
- Store SHA-256 `79685d63f1a6fe670a4fd142e0cdc7083ff68194dd2cda1dc26aaca77887c2c9`.
- Projection SHA-256 `b1191f636869c84a23af7838bee3cf358694919281c57922ddf6698cb8f510e3`.
- Optimization report SHA-256 `44b632540de9aa1007cb2822ebbcae8778a072ae9e2ec12019f739080a3f7b3e`.
- PR4 harness SHA-256 `11be7663d6e2b74744dc61e9d96930c70c1cd5529ce77c8e5086b4531777c3d5`.
- PR4 measurement table SHA-256 `e6b70ad2872808cdce44957586fdd59cd08cd62b26a84a84b20e2d436dc22c2c`.
- PR4 hardware inventory SHA-256 `51520e87f0d20b6570713bcf08c8c75ac11baca90434a6b2dd0f648d96e1778e`.
- Published v1.8 measurement table SHA-256 `15ec4a20a02e3732b57518955920d495a3367e6e192dfd649681275ba62891b4`.
- Published v1.8 resource review SHA-256 `c2999dd8a32823557438ba748469823eec397d1672dbaed5ca369556118b9caf`.
- v1.8 archive SHA-256 `0aaff231b4a3a2436f52de7c391f08c8792c142206341bf7868cd328a3e62cf1`. That digest is the previous archive. It is not the digest of this zip.
