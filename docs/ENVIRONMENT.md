# Environment inventory

Collected on 2026-12-24. Serial numbers and account names were not stored. The machine-readable copy is `reports/host_inventory.json`.

| Item | Value |
|---|---|
| OS caption | Windows 11 Home, build 26300, 64-bit (`Win32_OperatingSystem`) |
| Python platform string | `Windows-10-10.0.26300-SP0` (CPython's platform label for this build) |
| Power plan | Balanced (`381b4222-f694-41f0-9685-ff5bb260df2e`) |
| CPU | AMD Ryzen 7 8700F 8-Core, 8 physical / 16 logical |
| RAM | 31.59 GB installed, about 20.7 GB available at inventory time |
| GPU | NVIDIA GeForce RTX 5070, driver 610.88, 12227 MiB VRAM |
| CUDA toolkit directories | `v13.2`, `v13.3` under `C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA` |
| Project Python | CPython 3.11.15 in `.venv` |
| Default system Python | CPython 3.14.4, not used for this project |
| Disk C: | NTFS, about 103 GB free at the first inventory |
| Network | HTTPS to PyPI, Zenodo, DANDI, Mendeley, and Dryad responded |

The dossier's expected CPU was an AMD Ryzen 5. The live processor is a Ryzen 7 8700F. GPU, RAM, and the Windows host match the expected class.

PyTorch was not installed. No foundation-model weights were loaded. CPU package power is not exposed by the sampler (`package_power_w` is null). GPU power and temperature are present in `nvidia-smi` rows inside `reports/telemetry/telemetry.csv`.
