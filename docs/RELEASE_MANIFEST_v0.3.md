# Release manifest — research record v0.3

This file was written after the archive closed. It is not a member of `Brain_Inspired_Research_Record_v0.3.zip`. The copy of `docs/BUILD_STATUS.md` and `docs/RESEARCH_PUBLICATION_STATUS.md` inside that zip is the earlier text and does not contain this digest.

## Archive

- File: `Brain_Inspired_Research_Record_v0.3.zip`
- Build copy: `packaging/out/Brain_Inspired_Research_Record_v0.3.zip`
- Sibling copy, beside the untouched v0.1 and v0.2 archives: `Brain_Inspired_Research_Record_v0.3.zip`
- Zip members: 166, of which 165 are project files and one is `SHA256SUMS.txt`
- Bytes: 677477
- SHA-256: `b16bcb13351e88cda3310c81e9eef88f0044bbb2063e155a01c373a19d568a6d`
- The same digest is in `Brain_Inspired_Research_Record_v0.3.sha256` beside each copy
- `zipfile.ZipFile.testzip` returned no corrupt member
- Every `SHA256SUMS.txt` line matched the member bytes
- The E262 member hash is `789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b`

## Closed archives, rechecked after the build

- v0.2: `066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a`, 610682 bytes, both copies
- v0.1: `ff24c6cc0e7d84760e83dfb967060f2dd837bbd82536b5c81a8ab6b25fdf9934`, 180812 bytes, both copies

Those files were not overwritten.

## Included

- Implementation source through the E262 comparison, including tests.
- Experiment records E225 through E262, including the failed synthetic gate and earlier negative results.
- Decision records through D-037, research requirements, and architecture documentation.
- `docs/RELEASE_NOTES_v0.3.md`, `docs/LICENSE_ANALYSIS.md`, and `docs/RELEASE_CANDIDATE.md`.
- `pyproject.toml`, `requirements.lock.txt`, and `README.md`.
- Data-acquisition manifests. They name licenses and DOIs. They do not contain the raw files.
- Member checksums in `SHA256SUMS.txt`.

## Excluded

- `data/raw/`, including the Physarum workbook, the Chara archive, human neural recordings, and other third-party biological files.
- `logs/`, because the acquisition log contains local paths.
- `reports/host_inventory.json` and `reports/experiment_outputs.json`.
- `experiments/D04/overview_text_sample.json`.
- Virtual environments, caches, SQLite files, and `packaging/out/`.
- The closed v0.1 and v0.2 zip files.
- Git history. The repository has no commits.
- Credentials and private configuration.
- The archive digest. It lives only in the sibling `.sha256` files.

The packager refused any member containing an unescaped local user path or a credential-shaped token. That scan found none in the packaged set.

Two frozen files still contain JSON-escaped Windows paths: `experiments/E225/result.json` and `experiments/E228/workbook_audit.json`. They were not rewritten, because those records are immutable. The same escaped form was already inside v0.2. A public export still needs a redacted copy of those two files. Editing the originals is not that copy.

## Platforms

| Platform | Role considered | What was published |
|---|---|---|
| GitHub | Authoritative source for code, tests, records, and docs | Nothing. No repository was created. |
| Hugging Face | Model, synthetic dataset, or benchmark artifacts when they add something the code archive does not | Nothing. No empty model repository was created. |
| Kaggle | Notebooks or synthetic datasets when useful | Nothing. The lane analysis depends on a third-party workbook that is not cleared for upload. |

## Not selected

No license has been chosen. Apache-2.0 for original code and CC BY 4.0 for original documentation remain recommendations. Third-party datasets and papers keep their own licenses. The archive does not grant a license.
