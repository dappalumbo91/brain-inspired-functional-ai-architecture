# Research publication status

Date: 2026-12-26. This file records the experiment through E272. The manuscript still stops at E271, and its update follows this record. It does not contain the digest of the archive built after this file. The v1.3 digest is the sibling sidecar and the v1.3 release body. The v1.2 digest is in `docs/RELEASE_INDEX.md`.

## Implemented and tested

The package is `aia_research` 0.1.0. `python -m pytest` after the E272 pin: 196 passed in 8.62s. The E271 pin remains 188 passed in 11.17s. The E270 pin remains 182 passed in 11.10s. The E269 pin remains 176 passed in 8.97s. The E268 checkpoint remains 170 passed in 9.11s. The E267 checkpoint remains 165 passed in 11.70s. The E266 checkpoint remains 160 passed in 11.09s. The E265 checkpoint remains 154 passed in 10.28s. The E264 checkpoint remains 150 passed in 10.11s. The E263 checkpoint remains 142 passed in 11.53s. E232 through E272 have result files. None of those experiments is accepted as architecture.

E272 result SHA-256 is `85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123`. Part A bound a nonzero setpoint and completed 240 strict counts, 160 of them on held-out setpoints. Part B constructed 240 missing counts at a supplied setpoint and did not execute when training was empty. The two scores stay separate. Generic parameter binding was not supported. The architecture is not accepted. E271 result SHA-256 remains `a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab`. Part A selected between two stored counts from independent facts and completed 40 count operations. Part B constructed a missing count when training rows were present and did not execute when they were empty. The two scores stay separate. A refusal is not counted as the other count. The architecture is not accepted. E270 result SHA-256 remains `ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb`. Its published task-solution count of 40 is 20 executions and 20 refusals. That published field was not rewritten. E269 result SHA-256 is `c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b`. The evidence check withheld a stale, missing, or conflicting record and still executed the stored count when the record supported the contract. It did not detect a hidden label that names the other count. The architecture is not accepted. E268 result SHA-256 remains `c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e`. Descriptor retrieval transferred the stored counts. Contextual construction solved more scored problems than fresh and is not an improvement under the preregistered rule, because the lying request was applied. E267 result SHA-256 remains `1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8`. The full controller completed that bench and the matched ablations did not. E266 result SHA-256 remains `68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675`. The accepted abstraction did not improve later acquisition over fresh synthesis. E265 result SHA-256 remains `4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95`. E264 result SHA-256 remains `0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38`. E263 result SHA-256 remains `ebbd81e78e589c32524c46d524cce74ad26e1afd16769daad9b5984d9e950a9f`. E262 result SHA-256 remains `789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b`.

Architecture Alpha is a separate prototype. The E269 comparison is not an accepted architecture.

## Archived locally

v0.5 remains SHA-256 `09d7ac7a99ff4c912154e10eb19af6248f50ab72e1e1d1c4f31ae5c3c227dba6`. v0.4 remains SHA-256 `d213570fdea2d07c1fc7fc9b8d8a3090da41532c8c8c013c90f4b22f796c8ad3`. v0.3 remains SHA-256 `b16bcb13351e88cda3310c81e9eef88f0044bbb2063e155a01c373a19d568a6d`. v0.2 and v0.1 are unchanged. v0.6 remains the published E265 archive. v0.7 remains the published E266 archive. Its digest is in `docs/RELEASE_INDEX.md` and was not written back into D-045, the v0.7 notes, or the v0.7 manifest. v0.8 remains the published E267 archive, SHA-256 `db9cb13fba5cefa1048747decd00a2288851475267385a840149ac90d4feb880`. That digest is in `docs/RELEASE_INDEX.md` and was not written back into D-047, the v0.8 notes, or the v0.8 manifest. v0.9 remains the published E268 archive, SHA-256 `2ff35d13b96a6fd4a7a98b7e7af64dde7f207fc14b287cf74c08297b4646a987`. That digest is in `docs/RELEASE_INDEX.md` and was not written back into D-049, the v0.9 notes, or the v0.9 manifest. v1.0 is the published E269 archive, SHA-256 `38c465ccf14a5dc3570691220ea5f4db8af1f3b5c4b87e74487e9cc51f562c8d`. That digest is in `docs/RELEASE_INDEX.md` and was not written back into D-051, the v1.0 notes, or the v1.0 manifest. v1.1 is the published license-and-manuscript archive, SHA-256 `8437a1207d2779070f10fb44bbaf7ff5dffb10f72126f6a1b51dfd6b9a99c9b8`. That digest is in `docs/RELEASE_INDEX.md` and was not written back into D-052, the v1.1 notes, or the v1.1 manifest. v1.2 is the published E270 archive, SHA-256 `27b31a9fbf8de86158218a81209059fb3a3ffbea8eff32863afbb3047459c982`. That digest is in `docs/RELEASE_INDEX.md` and was not written back into D-054, the v1.2 notes, or the v1.2 manifest. v1.3 is the published E271 archive. Its digest is the sibling `.sha256` file and the v1.3 release body, and it is not inserted here. A later archive is not part of this record.

## Published

The public repository is https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture. Commit `d62281e62b7b1578d1f8b05953b702be48676685` is the reviewed source through E264. Commit `eb2d0174352039cd41f2ca067a28002cf3ea88c7` records E265. Commit `16067a57b88104b8ae54f47ced8ac4f5047a31b0` records E266. Commit `a29290dc1f777665694ba055fda7a3a979434767` records E267. Commit `8b73d549c2270947a10da64eaa593dd8cce76589` records E268. Releases `v0.5` through `v1.0` carry those archives. Commit `486a03ed18eeda30abc75cdd40b4c62a54fb3293` records E269. Those releases were published without a license file inside the archives. Commit `2d653b355bdf282c6d2d885b04ce78f32c185ad6` records D-052 and the manuscript through E269. Release `v1.1` points at that commit. Commit `11a1bc37f2b0605b17b40a73c132148f28e9721c` records E270. Release `v1.2` points at that commit. Commit `8ed3a75139284a4ecc7ee54e160ba997ef5540b8` records E271. Commit `dcbcf0ec6e20205abbaece92c06edd7c3b94c3af` records the manuscript through E271. Release `v1.3` points at that commit. The E272 commit is this record. The manuscript still stops at E271, and its update follows this record. The later archive digest is not inserted into this file. The repository About text names Apache-2.0 for original software and CC BY 4.0 for the manuscript. `LICENSE` was not edited for that metadata change. Hugging Face and Kaggle were not given a new upload.

## Decided

1. Repository name: `brain-inspired-functional-ai-architecture`.
2. Visibility: public.
3. Commit author name: damian arthur palumbo.
4. Repository-local email: the GitHub noreply address for account 212762660. Global git identity was not changed.

## Still open

1. External contributor terms. None are in force. No external commit exists.
2. A Zenodo deposit. None has been made, and no DOI exists. See `docs/ZENODO_PREPARATION.md`.
3. The WESAD license conflict, and any other third-party material named in `LICENSING.md`.

D-052 selects Apache-2.0 for original software and CC BY 4.0 for the manuscript and original explanatory prose. The two grants are separate. Archives v0.1 through v1.0 contain no license file and are unchanged. Third-party datasets and papers keep their own licenses.

## Platforms

GitHub is the canonical remote. Hugging Face waits for an original model or benchmark artifact. Kaggle waits for a shareable notebook or synthetic benchmark. The Physarum workbook and human neural recordings stay local.

## Blockers

The license choice is recorded in D-052. Two frozen results still contain local paths on disk. The public commit and v0.5 carry the redacted copies described in `docs/PUBLIC_EXPORT_REDACTION.md`.
