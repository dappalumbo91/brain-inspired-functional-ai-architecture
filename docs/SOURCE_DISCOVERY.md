# Source discovery and acquisition

GitHub, Hugging Face, and Kaggle are available as local research tools. They widen the set of implementations, datasets, and models that can be inspected. They do not become a required platform, and a find is not adopted because it is popular.

The package command `discover` only reads and extends `reports/discovery_registry.json`. It does not call those CLIs, download files, or upload anything. Shell checks below were run from this project directory in the same Windows user session. Tokens were not printed into this document, the registry, or the logs.

## Authentication checked on 2026-12-24

| Tool | What was run | Result |
|---|---|---|
| GitHub CLI `gh` | `gh auth status` | Logged in to github.com as `dappalumbo91` through the keyring. Active account. HTTPS git protocol. Scopes `gist`, `read:org`, `repo`, `workflow`. |
| Hugging Face CLI `hf` | `hf auth whoami` | `user=dappalumbo91`. Client `huggingface_hub` 1.33.0. The client printed an update notice for 2.8.0. It was not updated. |
| Kaggle CLI `kaggle` | `kaggle auth login` without `--force` | Already logged in as `damianpalumbo`. No browser was opened. Installed version 2.1.2. The client printed an upgrade notice for 2.2.6. It was not upgraded. |

`kaggle auth login --help` was read first. `--force` starts a fresh login and was not used. The status commands were enough to see the account. Credential files were not opened.

Authentication does not override a license. A gated model still needs the approval the publisher requires. A dataset's own terms still apply.

## How the tools are used

GitHub (`gh`): find and inspect open implementations, memory systems, routing, network code, hardware interfaces, FPGA and RTL projects, issues, and versioned source. Record the repository, the commit, and the license before any copy is relied on.

Hugging Face (`hf`): find checkpoints, adapters, tokenizers, datasets, and evaluation files. Pin the revision. Prefer a single file over a whole repository. Record parameter size and a memory estimate against the 12227 MiB RTX 5070 before a weight file is downloaded. Record the license.

Kaggle (`kaggle`): search biological, neuroscience, behavioral, scientific, and machine-learning datasets. List files and the license before a download. Download only files named in an approved experiment.

For every acquisition:

- Keep the source URL, the repository or dataset id, and the version, revision, or commit.
- Record the exact byte size and a SHA-256 of the stored file.
- Check the license and the permitted uses before the file is used.
- Keep raw files under `data/raw`, apart from derived data and experiment outputs.
- A large download needs a written resource justification. The acquisition budget in `configs/safety.json` remains 1 GB.
- Observe the platform's rate limits.
- Do not add a paid API, a cloud inference dependency, or a requirement that a later machine create an account.
- Do not upload private project material, datasets, credentials, or experimental results.

When the question is an alternative to a mechanism already in the tree, inspect more than one independent implementation and compare behavior, requirements, and limits. Availability is not a selection criterion.

## Registry

`reports/discovery_registry.json` is the machine record. `docs/RESEARCH_DISCOVERY_REGISTRY.md` states the fields. An entry records what was found, which architectural problem it might bear on, whether it is an implementation, dataset, model, or research result, whether it can be used under the constraints above, what a test would cost, what alternatives are already known, and which experiment would decide usefulness.

Adding an entry does not authorize the experiment. `acquisition_allowed` in `src/aia_research/discovery.py` refuses a download. Real downloads stay on the existing acquire path, with a license, a byte count, a SHA-256, and a justification.

The registry can propose a candidate for a person to evaluate. It cannot approve its own next experiment, grant a permission, or promote a weight.
