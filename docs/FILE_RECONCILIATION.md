# File reconciliation

Compared on 2026-12-24. Original zip files were not modified.

## Version chain in `Desktop\brain 1`

Present zips: v0.2, v0.4, v0.5, v0.6, v0.7, v0.8, v0.9, v1.0, v1.1, v1.2, v1.3, v1.4, v1.5, v1.6, v1.8, plus `Grok_Build_Handoff_v1.0.zip`.

No v0.1, v0.3, or v1.7 zip is in the folder. The v1.8 dossier changelog still records a v1.7 / Phase 15 entry. v1.8 is cumulative through Phase 16, so the missing v1.7 zip is a gap in the local archive, not a second current baseline.

## Handoff versus v1.8

These pairs have identical SHA-256:

| Handoff path | v1.8 path | SHA-256 |
|---|---|---|
| `Handoff_Extras/DATA_ACQUISITION_MANIFEST_v0.2.csv` | `DATA_ACQUISITION_MANIFEST_v0.2.csv` | `29ba00a9bd31a82b6909ce91f45bf473af234310969957b5b76d6f0c29954e2d` |
| `Handoff_Extras/PHASE16_EVIDENCE_DATA_EXPANSION.md` | same filename | `aa6afae11bbf43109e2e8fb4bcc89862b17ab8f632a675c4263db43209ef6ef5` |
| `Handoff_Extras/COGNITIVE_RUNTIME_INTERFACE_SPEC_v0.1.md` | same filename | `216c9a0155a4cdf71e2dfae9612dfdcd344c107147db6723fbb3832dcea7309f` |
| `Handoff_Extras/Brain_Inspired_AI_Model_Backend_Matrix_v1.6.md` | `MODEL_BACKEND_MATRIX.md` | `f70f7569640c3f96eedb74bb4be0bc82600a0db36c01fe9ea7a8bb07df7c9cad` |
| `Research_Baseline/.../README.md` | `README.md` | `de7faf62fe21c08f2aae41673270550114cb8421bbe5034f008f7a6b4693ecf2` |

The authoritative bytes are the v1.8 zip. The handoff copies match those bytes. The matrix filename differs; the content does not.

`GROK_BUILD_PROMPT.md` matches the build directive given in the session. `START_HERE.md` points at that prompt and at the extracted baseline.

## Disagreements kept, not erased

- The README says the expected CPU is an AMD Ryzen 5. The live machine is an AMD Ryzen 7 8700F, 8 cores / 16 threads. The live inventory wins for implementation choices. The dossier text was not edited.
- Phase 16 validation says "E206–E231 are proposals only." The README says "E178–E231 are proposals." Both are usable together: E1–E177 are a design record, and none of E1–E231 has an execution log in the bundle.
- Manifest v0.1 is retained inside v1.8. Manifest v0.2 is the acquisition list this workspace validates. v0.1 is history.
- D06 (Aperta fish positions) has no explicit license in the manifest. It was not downloaded.
- D10 (WESAD) remains a license conflict. It was not downloaded.
- D24 (JHU fish) is CC BY-NC 4.0. It was not downloaded in the first batch. The decision log records why.

## Implementation copies

`project/data/manifests/` holds a copy of manifest v0.2 CSV and JSON for the code to read. `project/src/aia_research/schemas/` holds copies of the five JSON Schemas and the TLA+ scaffold. Those copies are inputs. The research zip remains the source of truth.
