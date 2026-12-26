# Release manifest — research record v0.5

This manifest is written before the zip is created, so it is a member of `Brain_Inspired_Research_Record_v0.5.zip`. The archive SHA-256 is not known until the zip is closed. It is written beside the zip and is not inserted back into this file.

## Closed archives, required unchanged

- v0.4: `d213570fdea2d07c1fc7fc9b8d8a3090da41532c8c8c013c90f4b22f796c8ad3`, 747544 bytes
- v0.3: `b16bcb13351e88cda3310c81e9eef88f0044bbb2063e155a01c373a19d568a6d`, 677477 bytes
- v0.2: `066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a`, 610682 bytes
- v0.1: `ff24c6cc0e7d84760e83dfb967060f2dd837bbd82536b5c81a8ab6b25fdf9934`, 180812 bytes

## Included

- Implementation source, tests, and the Architecture Alpha prototype under `prototypes/architecture_alpha/`.
- Experiment records E225 through E264, including the E264 miss and earlier negative results.
- Decision records through D-041, the project objective, and the Alpha specification.
- Redacted bytes for `experiments/E225/result.json` and `experiments/E228/workbook_audit.json`, plus the same bytes under `packaging/public_export/`.
- Data-acquisition manifests. They do not contain the raw files.
- Member checksums in `SHA256SUMS.txt`.

## Redaction

| Member | SHA-256 stored in this archive |
|---|---|
| `experiments/E225/result.json` | `39f1f683ed20d32630bbd9b21c09a0f87f92020b1a9b2f193cba40e5f8fc4b23` |
| `experiments/E228/workbook_audit.json` | `907c9d5347cffa8000a7a95a402789565e5a443aa24d47e52d25fe9f0ced0b75` |

The on-disk originals remain `a6b207bb961f473e8095f0d8b16973204db021a914796fa6461ade7323f23be8` and `ac64bccc3dbbbcb8a016c60effe31a2f8befc6f9888b7a3f9a8e46f85cc2c691`. They are not the zip members.

## Excluded

- `data/raw/`, including the Physarum workbook, the Chara archive, and human neural recordings.
- `logs/`, host inventory, experiment-output paths, and the D04 overview extract.
- Virtual environments, caches, SQLite files, and `packaging/out/`.
- The closed v0.1, v0.2, v0.3, and v0.4 zip files.
- Credentials and private configuration.
- The archive digest.

## Experiments named in this record

- E262 result SHA-256 `789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b`. Gate failed. Not reinterpreted.
- E263 result SHA-256 `ebbd81e78e589c32524c46d524cce74ad26e1afd16769daad9b5984d9e950a9f`. Primary cause unresolved. Identifiability limitation recorded. Biology not refit.
- E264 result SHA-256 `0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38`. Count acquisition 0 of 20. Not installed.

## Repository

The public repository is https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture. It was empty when this manifest was written. No license has been chosen. The author name damian arthur palumbo is recorded for a later commit. The email was not available, so no commit was created and no git identity was written.
