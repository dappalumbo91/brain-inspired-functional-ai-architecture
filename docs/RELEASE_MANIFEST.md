# Release manifest — research record v0.2

The archive was closed before this file was written, so this manifest is the working-tree record and is not a member of the archive. The archive itself contains `docs/RELEASE_NOTES.md` and `SHA256SUMS.txt`. D-036, which registers E262, was written after the archive closed. The archive was not rebuilt, and E262 is not a member.

## Archive

- File: `Brain_Inspired_Research_Record_v0.2.zip`
- Build copy: `packaging/out/Brain_Inspired_Research_Record_v0.2.zip`
- Downloadable copy, beside the untouched v0.1 milestone zip: `Brain_Inspired_Research_Record_v0.2.zip`
- Members: 156, of which 155 are project files and one is `SHA256SUMS.txt`
- Bytes: 610682
- SHA-256: `066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a`
- The same digest is in `Brain_Inspired_Research_Record_v0.2.sha256`
- Zip integrity test passed. Every listed member matched its SHA-256.
- The v0.1 milestone zip was not overwritten. Its SHA-256 remains `ff24c6cc0e7d84760e83dfb967060f2dd837bbd82536b5c81a8ab6b25fdf9934`, 180812 bytes.

## Included

- Implementation source, including the E261 dependence analysis.
- Automated tests.
- Experiment records E225 through E261, including negative and diagnostic results.
- Research documentation, decision history, and the architecture changelog.
- `pyproject.toml`, `requirements.lock.txt`, and execution instructions in `README.md`.
- Data-acquisition manifests and retrieval instructions. The manifests name licenses and DOIs. They do not contain the raw files.
- Project-generated synthetic NWB fixtures.
- Member checksums in `SHA256SUMS.txt`.

## Excluded

- `data/raw/`, including the Physarum workbook, the Chara archive, human neural recordings, and other third-party biological files.
- `logs/`, because the acquisition log contains local paths.
- `reports/host_inventory.json`, because it identifies the machine.
- `reports/experiment_outputs.json`, because it contains local paths.
- `experiments/D04/overview_text_sample.json`, a multi-page extract of a third-party overview.
- Virtual environments, caches, SQLite files, and `packaging/out/`.
- Git history. The repository has no commits.
- Credentials and private configuration.

A packager scan refused any member containing a local user path or a credential-shaped token. The scan found none in the packaged set.

## Platforms

| Platform | Role considered | What was published |
|---|---|---|
| GitHub | Authoritative source for code, tests, records, and docs | Nothing. No repository exists for this project, and creating one needs approval. |
| Hugging Face | Model or dataset artifacts when they add something the code archive does not | Nothing. No model artifact exists, and a new dataset repository was not created. |
| Kaggle | Notebooks or synthetic datasets when useful | Nothing. The lane analysis depends on a third-party workbook that is not cleared for upload. |

## Not selected

No license has been chosen. The archive does not grant one.
