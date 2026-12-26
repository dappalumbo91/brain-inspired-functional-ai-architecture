# Licensing

Decision D-052, 26 December 2026. This file states the scope of that decision. It is not a custom license. The software terms are the Apache License, Version 2.0, in `LICENSE`. The manuscript terms are Creative Commons Attribution 4.0 International, stated in `paper/LICENSE`.

## Software

Original project-owned software is licensed under the Apache License, Version 2.0. That includes the Python package `aia_research`, the Architecture Alpha prototype under `prototypes/architecture_alpha/`, tests, packaging scripts, and configuration and schema files carried forward from the owner's earlier project handoff.

The copyright notice is in `NOTICE`. Individual source files do not each repeat the header. The `LICENSE` file is the official Apache text and is not a paraphrase.

Apache-2.0 permits use, modification, and redistribution, including commercial use, and it includes a patent grant from contributors for claims necessarily infringed by their contributions. It does not guarantee royalties. It does not stop anyone else from selling or using the licensed software. The Open Source Initiative states that open-source software may be used commercially and sold, and that a recipient generally cannot be stopped from selling it as well (`https://opensource.org/faq`). Charging for a copy, a service, support, or a warranty is a different thing from an exclusive right over code that has been distributed under Apache-2.0.

The project owner may offer a product, an optimized distribution, a managed service, or a paid deployment built around rights the owner still controls. This decision does not register a trademark, does not create a dual license, and does not add a noncommercial restriction.

## Research writing

Original manuscript text, original figures drawn for that manuscript, and original explanatory research prose in `docs/` are licensed under CC BY 4.0. The paper directory carries its own license notice. A documentation license does not license the software, and the software license does not by itself license the manuscript.

Attribution for the manuscript is stated in `paper/LICENSE`.

## What this decision does not cover

A repository-level license does not override a third-party license.

The following stay under their own terms and are not placed under Apache-2.0 or the project's CC BY 4.0 grant merely by being mentioned:

- Files under `data/raw/`, including the Physarum workbook and video, the Chara archive, the honeybee workbook, and human neural recordings. Those files are omitted from the public research-record archives. Upstream licenses named in `docs/DATA_ACQUISITION_REPORT.md` and `data/manifests/` still apply. CC BY 4.0 on an upstream dataset does not make a local extract a project-owned work, and it does not license the people in a clinical recording.
- Cited papers and publisher PDFs. They were not redistributed. Cite them. Do not treat a quotation or a DOI as a license to copy the paper.
- Dependencies installed into `.venv`. They are not vendored in this repository. Each package keeps its own license.
- Experiment records may name an upstream license or a DOI. That mention does not relicense the upstream work.

## Historical archives

Releases v0.1 through v1.0 were published without a `LICENSE` file. Their zip bytes are unchanged. This decision does not rebuild them and does not insert a license into those archives. The Apache-2.0 and CC BY 4.0 grants apply to the project tree from the commit that records D-052.

## Contributions

Every commit currently in the repository is by Damian Arthur Palumbo. No external contribution is present to relicense.

External contributions are not accepted until the owner makes a separate decision about contributor terms. This file is not a contributor license agreement. It does not say the project can relicense someone else's work.

## Unresolved rights

- WESAD was not acquired. The manifest records a conflict between UCI metadata marked CC BY 4.0 and an original academic or non-commercial statement. That conflict is unresolved.
- The JHU electric-fish archive is CC BY-NC 4.0. It was not downloaded. Non-commercial terms are not compatible with this project's open-source grant, so those bytes stay out.
- The Dryad nest-site download failed with HTTP 401 and 403. Nothing was stored.
- No patent search was done. The Apache patent grant is the grant in that license. It is not a finding that third-party patents do not exist.
- Coding agents assisted implementation. The owner directed the architecture, the experiments, and the decision to license the original material the owner has the rights to license. This file does not make a legal claim about the copyrightability of machine-assisted text.
