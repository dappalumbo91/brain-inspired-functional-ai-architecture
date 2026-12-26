# Research and capability discovery registry

Machine record: `reports/discovery_registry.json`.

An entry is a find worth evaluating. It is not an approved component and not a download. The command `python -m aia_research discover` reloads this file and inserts any missing seed entries. It does not open a network connection.

## Fields

| Field | What it holds |
|---|---|
| id | Stable id, `RD-` plus a number. |
| discovered | What was found, in one concrete description. |
| architectural_problem | Which problem in this project it might help. |
| kind | `implementation`, `dataset`, `model`, `research_result`, or `tool`. |
| usability | Whether it can be used under local, license, and hardware constraints. |
| cost_to_test | What it would take to test it, including data and compute. |
| alternatives | Other methods already known, including ones already scored. |
| decisive_experiment | The comparison that would show whether it is useful. |
| source_url | Stable URL or DOI. |
| version_or_revision | Citation, commit, or revision. |
| license | Terms that were actually checked. |
| downloaded | False until a file is stored. A true value also requires bytes, SHA-256, and `resource_justification`. |

Notes are scrubbed for token-shaped strings before they are stored. Entries may not carry credential or upload fields.

## Seed entries

These three were read as primary literature during the E232 and E233 reconstruction. No PDF and no dataset was downloaded for them.

| Id | Find | Problem | Decisive experiment |
|---|---|---|---|
| RD-001 | Honeybee cross-inhibition, dance decay, and site quorum. DOI 10.1126/science.1210361, with the 2003, 2004, and 2008 papers named in the biological reference. | Evidence dependency and collective commitment. | A new simulation of recruitment, targeted inhibition, decay, and quorum, scored against the published patterns on seeds other than E232. |
| RD-002 | *Eigenmannia* sensory-slip regulation with two controllers. DOI 10.1016/j.cub.2018.11.002. | Action-conditioned observation. | A model that can switch sensing movement, task movement, and the noise equation separately, and that reports calibration apart from error. |
| RD-003 | *Gnathonemus* sensorimotor changes during object-detection learning. DOI 10.1523/JNEUROSCI.1024-19.2019. | RQ-001, self-influence during learning. | A record that marks observations as action-conditioned, compared with a matched run whose sensor was placed independently. |

Further finds from `gh`, `hf`, or `kaggle` are added the same way, after the license and the resource cost are known. The capability-expansion principle is the reason to look. The registry does not choose the next capability by itself.
