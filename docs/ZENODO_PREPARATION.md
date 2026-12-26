# Zenodo preparation

No Zenodo record exists for this project. No DOI has been minted. No account is connected. This note is a checklist for a later decision. It is not a deposit.

## What GitHub and Zenodo document

GitHub's documentation on referencing and citing content says that Zenodo can archive a public GitHub repository and issue a DOI, and that Zenodo issues a new DOI when a new GitHub release is created. The documented steps are: sign in to Zenodo with GitHub, authorize the Zenodo application, open Zenodo's GitHub page, and turn the repository on. The repository must be public. A license should be present so readers can see the reuse terms. Organization-owned repositories may need an owner to approve the application.

Zenodo's own help page on archiving a release describes the same connection and says the resulting record is a software record. Enabling the integration archives the repository associated with the GitHub release. That archive is not the same object as the research-record zip attached to the release. A later deposit has to say which object the DOI names.

Do not put a DOI in a Zenodo metadata file in order to attach this repository to an existing record. Zenodo's integration documentation says that field does not reserve a DOI or link an existing record.

## Before any deposit

- The owner approves the manuscript text and the date.
- The owner connects the account. This repository does not store a Zenodo token.
- The metadata names Damian Arthur Palumbo as the creator.
- The software license is Apache-2.0. The manuscript license is CC BY 4.0. A single Zenodo record should not collapse those scopes.
- The description repeats the limits in the manuscript: Architecture Alpha is not an accepted architecture, and the experiments do not establish general intelligence or biological correspondence.
- Related identifiers can point at the GitHub release. They must not invent a DOI.

## Metadata sketch, not uploaded

- Title: Brain-Inspired Functional AI Architecture.
- Creator: Damian Arthur Palumbo.
- Type: software, if the object is the repository; a manuscript deposit would be a different record.
- License for the software object: Apache-2.0.
- Version: the GitHub release tag chosen at deposit time.
- Repository: https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture

No `.zenodo.json` file is added until that approval. Adding one now could be read by a later integration before the text is approved.
