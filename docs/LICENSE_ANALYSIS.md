# License analysis

Date: 2026-12-26. D-052 selects the licenses below. The paragraphs that follow were written as a recommendation. The selection does not rewrite them into an earlier decision, and it does not rebuild archives v0.1 through v1.0.

## Selection

| Material | License | Status |
|---|---|---|
| Original project-owned software | Apache-2.0 | Selected in D-052. Text in `LICENSE`. Scope in `LICENSING.md`. |
| Original manuscript and original explanatory research prose | CC BY 4.0 | Selected in D-052. Notice in `paper/LICENSE`. |
| Third-party datasets, papers, and extracts | Their original licenses | Excluded from both grants. |

## Recommendation, as it stood before D-052

| Material | Suggested license | Status before D-052 |
|---|---|---|
| Original implementation code | Apache-2.0 | Not yet selected |
| Original research documentation | CC BY 4.0 | Not yet selected |
| Third-party datasets, papers, and extracts | Their original licenses | Excluded from any blanket relicensing |

## What must stay separate

- The Physarum workbook, the Chara archive, human neural recordings, and other files under `data/raw/` stay out of the public record. Their manifests name the upstream licenses and the redistribution limits.
- A CC BY license on an upstream paper does not license a local extract or a derived workbook for redistribution.
- Original code and original documentation can carry different licenses. A later `LICENSE` file for code would not by itself license the research notes, and a documentation license would not by itself license the code.
- Third-party source comments, schemas, and cited papers keep their own notices. They are not absorbed into a project license.

## What changed when the selection was made

D-052 adds `LICENSE`, `NOTICE`, and `LICENSING.md`. From that commit, original software in the tree is under Apache-2.0 and original research prose named in `LICENSING.md` is under CC BY 4.0. Archives v0.1 through v1.0 still have no license file inside them. Public visibility of the repository is not by itself the grant. The grant is the license files. Third-party material listed above stays excluded.
