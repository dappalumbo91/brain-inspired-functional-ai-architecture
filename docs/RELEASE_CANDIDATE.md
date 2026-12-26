# Release candidate

Date: 2026-12-26. This is a local preparation note. No repository was created, no visibility was changed, and no artifact was uploaded.

## Proposed repository

The project directory is the proposed repository root. A name and a public or private visibility have not been chosen.

Draft description, not yet published:

Local research record for a brain-inspired functional architecture. Experiments E225 through E262 are executed comparisons. They are not accepted architecture. E262's synthetic gate did not separate a shared field, pairwise coupling, and a hybrid, so no biological mechanism is identified.

## Proposed contents

- `src/aia_research/` implementation and tests.
- `docs/` research requirements, decision history, experiment reports, and release notes.
- `experiments/E225` through `experiments/E262` result records, including negative results.
- `data/manifests/` acquisition manifests. The manifests name licenses and DOIs.
- `data/synthetic/` project-generated fixtures.
- `pyproject.toml`, `requirements.lock.txt`, and `README.md`.
- Member checksums added when an archive is closed.

## Excluded from publication

- `data/raw/`, including the Physarum workbook, Chara files, and human neural recordings.
- `logs/`, host inventory, experiment-output paths, and the Chara overview extract.
- Virtual environments, caches, SQLite files, and credential files.
- The closed v0.1 and v0.2 zip files. v0.3 is a new archive and does not overwrite them.

## Platform actions

| Platform | Action performed | Reason |
|---|---|---|
| GitHub | None. CLI is authenticated. | No approved name, visibility, license, author identity, or first-commit approval. |
| Hugging Face | None. CLI is authenticated. | No trained model and no project dataset cleared for upload. An empty model repository was not created. |
| Kaggle | None. CLI 2.1.2 is installed. | No notebook or synthetic benchmark has been approved for upload. The Physarum workbook stays local. |

Authentication was not treated as upload permission. Git `user.name` and `user.email` are unset locally and globally. They were not invented and were not written. A later identity, if supplied, would be set for this repository only.

## Approvals still required

1. Repository name.
2. Public or private visibility.
3. License for original code, and a separate license for original documentation. Apache-2.0 and CC BY 4.0 are recommendations in `docs/LICENSE_ANALYSIS.md`, not a selection.
4. Git author name and email.
5. Approval to make this research record the first commit.
