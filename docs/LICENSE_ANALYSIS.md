# License analysis

Date: 2026-12-26. No license is selected. This note records a recommendation and the separation that any later selection has to keep.

## Recommendation, not a selection

| Material | Suggested license | Status |
|---|---|---|
| Original implementation code | Apache-2.0 | Not selected |
| Original research documentation | CC BY 4.0 | Not selected |
| Third-party datasets, papers, and extracts | Their original licenses | Excluded from any blanket relicensing |

Selecting either suggested license still requires an explicit decision. This file does not apply Apache-2.0 or CC BY 4.0 to the work.

## What must stay separate

- The Physarum workbook, the Chara archive, human neural recordings, and other files under `data/raw/` stay out of the public record. Their manifests name the upstream licenses and the redistribution limits.
- A CC BY license on an upstream paper does not license a local extract or a derived workbook for redistribution.
- Original code and original documentation can carry different licenses. A later `LICENSE` file for code would not by itself license the research notes, and a documentation license would not by itself license the code.
- Third-party source comments, schemas, and cited papers keep their own notices. They are not absorbed into a project license.

## What is blocked until a selection exists

The archive must not be described as an open-source release. It must not be described as granting public reuse. No `LICENSE` file is added by this analysis.
