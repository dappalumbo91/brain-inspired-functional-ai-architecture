# Data acquisition report

Date: 2026-12-24. Budget: 1,000,000,000 bytes. Bytes stored: 224,344,247. Log: `logs/acquisition_results.json`. Presigned S3 query strings were removed from the log after download because they carried short-lived credentials.

A local SHA-256 identifies the bytes on disk. It matches a publisher checksum only where the table says so.

| ID | File | Bytes | License | SHA-256 | Check |
|---|---|---|---|---|---|
| D04 | `1_raw_data.zip` | 1,768,184 | CC BY 4.0 | `935b7d07ef4b19b9e3386b95e96d08c90557e4a07d0b7a736af7d5ea3396f1db` | Publisher SHA-256 matched. DOI `10.17632/nmpxg8z5mb.1`, version 1 |
| D04-overview | `1_data_overview.pdf` | 13,537,149 | CC BY 4.0 | `b5736ffc9aef239e874d8fe7dc31d5a71b08d2d8fe79f3bd39c6301f378f59e3` | Publisher SHA-256 matched |
| D21 | `Results_Final_030426.xlsx` | 109,830 | CC BY 4.0 | `409248e0f48fc8382bfb21819d2cf0b2c06000f341ad92c15bb237b28e765b63` | Publisher MD5 `1adc5aefa26c1d7a49e6395f678a240d` matched. DOI `10.5281/zenodo.10892587` |
| D22 | `sub-P11HMH_ses-20061101_ecephys+image.nwb` | 72,628,704 | CC BY 4.0 | `ed70cbaa4c9ac65a4365bb805e4fb2f8689de7e0f867f9a8247285980acf7781` | Local SHA-256 only. DANDI 000004 version `0.220126.1852`, DOI `10.48324/dandi.000004/0.220126.1852` |
| D23 | `sub-20_ses-2_ecephys+image.nwb` | 25,582,000 | CC BY 4.0 | `311de59768282dfe9bb7df249abf0e1efb5383981c6fe93d5760a32da9fe6270` | Local SHA-256 only. DANDI 000469 version `0.240123.1806`, DOI `10.48324/dandi.000469/0.240123.1806` |
| D18 | `Id10_Physarum.mp4` | 4,485,308 | CC BY 4.0 | `0a50db92e7175171813b4af5c8546a44674fd4f624092d02ed37d82661d572a8` | Local SHA-256 only. DOI `10.5281/zenodo.21908143` |
| D19 | lane-state zip | 106,233,072 | CC BY 4.0 | `8476b128a36a88335bf9fbc4c3474d125c79a8c17706d58db5dbd4860ff4eb83` | Local SHA-256 only. DOI `10.5281/zenodo.23000615` |
| D20 | Dryad `b6091` | not stored | CC0-1.0 on the API record | — | **Failed.** `HTTP 401` from `https://datadryad.org/api/v2/datasets/doi:10.5061/dryad.b6091/download`. A later check of `/downloads/file_stream/16930` returned `403`. No account was created. |

## Not downloaded

- D06: license not stated in the manifest.
- D10 WESAD: upstream non-commercial conflict left unresolved.
- D24 JHU electric fish: CC BY-NC 4.0, 230.5 MB. Allowed for local non-commercial use, deferred to keep this batch smaller. Not a license block.
- D25 and other multi-gigabyte sets: over the 1 GB budget or explicitly deferred.

Raw files stay in `data/raw/` and are excluded from the transfer zip. CC BY 4.0 and CC0 would allow redistribution with attribution. This package still omits the bytes, including the clinical NWB sessions.
