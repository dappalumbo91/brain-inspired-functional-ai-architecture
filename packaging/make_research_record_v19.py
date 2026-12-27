"""Build the v1.9 research-record zip. Do not overwrite v0.1 through v1.8."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = "Brain_Inspired_Research_Record_v1.9.zip"
PR4 = "0e23d92a0c93ce54ac49004bc94f435a0f5ae9e7"
CHAR = "e0ed87e992ad822ec1e3fd991df660c2f337942f"
PR3 = "6710fb9a9c3d6e57bf0dc06af4973d0e3303ef0a"
ALLOWED_EXTRA = {
    "docs/RELEASE_MANIFEST_v1.9.md",
    "docs/RELEASE_NOTES_v1.9.md",
    "packaging/make_research_record_v19.py",
    "src/aia_research.egg-info/PKG-INFO",
    "src/aia_research.egg-info/SOURCES.txt",
    "src/aia_research.egg-info/dependency_links.txt",
    "src/aia_research.egg-info/entry_points.txt",
    "src/aia_research.egg-info/requires.txt",
    "src/aia_research.egg-info/top_level.txt",
}
ALLOWED_PORCELAIN = {
    "?? docs/RELEASE_MANIFEST_v1.9.md",
    "?? docs/RELEASE_NOTES_v1.9.md",
    "?? packaging/make_research_record_v19.py",
}
FORBIDDEN = {
    "Brain_Inspired_Implementation_Milestone_v0.1.zip",
    "Brain_Inspired_Research_Record_v0.2.zip",
    "Brain_Inspired_Research_Record_v0.3.zip",
    "Brain_Inspired_Research_Record_v0.4.zip",
    "Brain_Inspired_Research_Record_v0.5.zip",
    "Brain_Inspired_Research_Record_v0.6.zip",
    "Brain_Inspired_Research_Record_v0.7.zip",
    "Brain_Inspired_Research_Record_v0.8.zip",
    "Brain_Inspired_Research_Record_v0.9.zip",
    "Brain_Inspired_Research_Record_v1.0.zip",
    "Brain_Inspired_Research_Record_v1.1.zip",
    "Brain_Inspired_Research_Record_v1.2.zip",
    "Brain_Inspired_Research_Record_v1.3.zip",
    "Brain_Inspired_Research_Record_v1.4.zip",
    "Brain_Inspired_Research_Record_v1.5.zip",
    "Brain_Inspired_Research_Record_v1.6.zip",
    "Brain_Inspired_Research_Record_v1.7.zip",
    "Brain_Inspired_Research_Record_v1.8.zip",
}
CLOSED = {
    "Brain_Inspired_Research_Record_v1.8.zip": "0aaff231b4a3a2436f52de7c391f08c8792c142206341bf7868cd328a3e62cf1",
    "Brain_Inspired_Research_Record_v1.7.zip": "d1bde5d1932dc3fa8a8d6be6227399b06a925643d1c35084f78caa360fa1a99f",
    "Brain_Inspired_Research_Record_v1.6.zip": "5531b23c426ba92962d7e6ddda8d8caf947a5a90ffe7425b4477eea81c21cde2",
    "Brain_Inspired_Research_Record_v1.5.zip": "9589eccaeabca1f98e1a0f3fc087b9563d419182df66d8fd93a6072d0242d890",
    "Brain_Inspired_Research_Record_v1.4.zip": "7b333148c973e8776cc7d4a007c3f0580122f34ba96575e76e012ffc20b1f248",
    "Brain_Inspired_Research_Record_v1.3.zip": "f814e80f62f8747044078507d309b043a0d83519d47da01fca402637e2b82d68",
    "Brain_Inspired_Research_Record_v1.2.zip": "27b31a9fbf8de86158218a81209059fb3a3ffbea8eff32863afbb3047459c982",
    "Brain_Inspired_Research_Record_v1.1.zip": "8437a1207d2779070f10fb44bbaf7ff5dffb10f72126f6a1b51dfd6b9a99c9b8",
    "Brain_Inspired_Research_Record_v1.0.zip": "38c465ccf14a5dc3570691220ea5f4db8af1f3b5c4b87e74487e9cc51f562c8d",
    "Brain_Inspired_Research_Record_v0.9.zip": "2ff35d13b96a6fd4a7a98b7e7af64dde7f207fc14b287cf74c08297b4646a987",
    "Brain_Inspired_Research_Record_v0.8.zip": "db9cb13fba5cefa1048747decd00a2288851475267385a840149ac90d4feb880",
    "Brain_Inspired_Research_Record_v0.7.zip": "c297424d0c5bf9770d63d2e4e7c5dd7d29ada52aac1594243d9e9afc11f801aa",
    "Brain_Inspired_Research_Record_v0.6.zip": "242f7ed53e61bfce83744842bc55b642b0cbaacd1b9f4fe49506d9c3c5a7fe73",
    "Brain_Inspired_Research_Record_v0.5.zip": "09d7ac7a99ff4c912154e10eb19af6248f50ab72e1e1d1c4f31ae5c3c227dba6",
    "Brain_Inspired_Research_Record_v0.4.zip": "d213570fdea2d07c1fc7fc9b8d8a3090da41532c8c8c013c90f4b22f796c8ad3",
    "Brain_Inspired_Research_Record_v0.3.zip": "b16bcb13351e88cda3310c81e9eef88f0044bbb2063e155a01c373a19d568a6d",
    "Brain_Inspired_Research_Record_v0.2.zip": "066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a",
    "Brain_Inspired_Implementation_Milestone_v0.1.zip": "ff24c6cc0e7d84760e83dfb967060f2dd837bbd82536b5c81a8ab6b25fdf9934",
}
REDACTED_MEMBERS = {
    "experiments/E225/result.json": "39f1f683ed20d32630bbd9b21c09a0f87f92020b1a9b2f193cba40e5f8fc4b23",
    "experiments/E228/workbook_audit.json": "907c9d5347cffa8000a7a95a402789565e5a443aa24d47e52d25fe9f0ced0b75",
}
ORIGINAL_MEMBERS = {
    "experiments/E225/result.json": "a6b207bb961f473e8095f0d8b16973204db021a914796fa6461ade7323f23be8",
    "experiments/E228/workbook_audit.json": "ac64bccc3dbbbcb8a016c60effe31a2f8befc6f9888b7a3f9a8e46f85cc2c691",
}
E264_SHA = "0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38"
E265_SHA = "4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95"
E266_SHA = "68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675"
E267_SHA = "1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8"
E268_SHA = "c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e"
E269_SHA = "c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b"
E270_SHA = "ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb"
E271_SHA = "a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab"
E272_SHA = "85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123"
E273_SHA = "ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5"
E274_SHA = "d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af"
STORE_SHA = "79685d63f1a6fe670a4fd142e0cdc7083ff68194dd2cda1dc26aaca77887c2c9"
PROJECT_SHA = "b1191f636869c84a23af7838bee3cf358694919281c57922ddf6698cb8f510e3"
INIT_SHA = "a178706798bdadcad5e0435520086f3a0ab82763495ef4c057010c25319296b8"
FIXTURE_SHA = "a9e034d8bb92a18b7ac1ba66b2b2777b9b13a55a9d63086c7cc6335c48ec397e"
SPEC_04_SHA = "e62d5a78ac705681e9151121a27ee8731db784f6e5a8fe8135c3bfd16704df44"
REVIEW_SHA = "69577628d2166313903612ab7d5ed3ee30fc9a3831b5c49c3d07c813f9f5f2d0"
SPEC_03_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
HARNESS_SHA = "f625736be969431a298d11c960a9fd20358d8b6aed93c7e7634a05ace28cc357"
MEASURE_SHA = "15ec4a20a02e3732b57518955920d495a3367e6e192dfd649681275ba62891b4"
HARDWARE_SHA = "b88f0a63ad314456dc1642672bc2268be5b3e1f1e6db34efb03b3092c25abab0"
RESOURCE_SHA = "c2999dd8a32823557438ba748469823eec397d1672dbaed5ca369556118b9caf"
PR4_HARNESS_SHA = "11be7663d6e2b74744dc61e9d96930c70c1cd5529ce77c8e5086b4531777c3d5"
PR4_MEASURE_SHA = "e6b70ad2872808cdce44957586fdd59cd08cd62b26a84a84b20e2d436dc22c2c"
PR4_HARDWARE_SHA = "51520e87f0d20b6570713bcf08c8c75ac11baca90434a6b2dd0f648d96e1778e"
PR4_README_SHA = "48e82cb76c67bc5192c777ef679b1b145e5f4c32423c315b9663dc7675d4012c"
OPTIMIZATION_SHA = "44b632540de9aa1007cb2822ebbcae8778a072ae9e2ec12019f739080a3f7b3e"
V18_SHA = "0aaff231b4a3a2436f52de7c391f08c8792c142206341bf7868cd328a3e62cf1"
V17_SHA = "d1bde5d1932dc3fa8a8d6be6227399b06a925643d1c35084f78caa360fa1a99f"
HISTORICAL_V18 = "Brain_Inspired_Functional_AI_Architecture_Research_v1.8.zip"
HISTORICAL_V18_SHA = "1b2f116b7987501515fabe4f66a7857e94a8ffd65f871d01981d7f1ec2fb24a1"
SKIP_DIR_PARTS = {".venv", "__pycache__", ".pytest_cache", ".git", "raw", "staging"}
SKIP_RELATIVE = {
    "reports/host_inventory.json",
    "reports/experiment_outputs.json",
    "experiments/D04/overview_text_sample.json",
}
SKIP_PREFIXES = ("logs/",)
SKIP_SUFFIXES = {
    ".pyc",
    ".part",
    ".sqlite",
    ".sqlite-journal",
    ".aux",
    ".log",
    ".out",
    ".toc",
    ".bbl",
    ".blg",
    ".fls",
    ".fdb_latexmk",
    ".synctex.gz",
}
TOKEN_PATTERN = re.compile(
    rb"(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)


def _leak_needles() -> tuple[bytes, ...]:
    user = "Users"
    home = "damia"
    return (
        ("C:\\" + user + "\\").encode(),
        ("C:/" + user + "/").encode(),
        ("/" + user + "/" + home).encode(),
        ("C:\\\\" + user + "\\\\").encode(),
    )


def include(path: Path) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    parts = set(path.relative_to(ROOT).parts)
    if parts & SKIP_DIR_PARTS:
        return False
    if relative.startswith(SKIP_PREFIXES) or relative in SKIP_RELATIVE:
        return False
    if path.suffix in SKIP_SUFFIXES or path.name.endswith(".synctex.gz"):
        return False
    if "packaging/out/" in relative or path.name in FORBIDDEN or path.name == ARCHIVE_NAME:
        return False
    return path.is_file()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_closed_archives() -> None:
    for name, digest in CLOSED.items():
        for path in (ROOT / "packaging" / "out" / name, ROOT.parent / name):
            if not path.exists():
                raise SystemExit(f"missing closed archive {path.name}")
            if _sha(path) != digest:
                raise SystemExit(f"closed archive changed {path.name}")


def _payload_for(path: Path) -> bytes:
    relative = path.relative_to(ROOT).as_posix()
    if relative in REDACTED_MEMBERS:
        original = _sha(path)
        if original != ORIGINAL_MEMBERS[relative]:
            raise SystemExit(f"original experiment bytes changed {relative}")
        redacted_path = ROOT / "packaging" / "public_export" / relative
        payload = redacted_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != REDACTED_MEMBERS[relative]:
            raise SystemExit(f"redacted export changed {relative}")
        return payload
    return path.read_bytes()


def _require_pr4_tree(files: list[Path]) -> None:
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if head != PR4:
        raise SystemExit(f"v1.9 archive must be built at {PR4}, found {head}")
    for ancestor_commit in (CHAR, PR3):
        ancestor = subprocess.call(["git", "merge-base", "--is-ancestor", ancestor_commit, "HEAD"], cwd=ROOT)
        if ancestor != 0:
            raise SystemExit(f"{ancestor_commit} is not an ancestor of the PR4 commit")
    porcelain = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines()
    unexpected = sorted(set(porcelain) - ALLOWED_PORCELAIN)
    if unexpected:
        raise SystemExit("working tree is not the PR4 commit plus release extras: " + ", ".join(unexpected))
    if (ROOT / "experiments" / "E275").exists():
        raise SystemExit("E275 must not be packaged")
    tracked = set(subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines())
    included = {path.relative_to(ROOT).as_posix() for path in files}
    missing = sorted(tracked - included)
    extra = sorted(included - tracked)
    if missing:
        raise SystemExit("tracked files missing from the archive: " + ", ".join(missing))
    if set(extra) != ALLOWED_EXTRA:
        raise SystemExit("unexpected extra archive members: " + ", ".join(extra))


def main() -> None:
    if ARCHIVE_NAME in FORBIDDEN:
        raise SystemExit("refusing to overwrite a closed archive")
    manifest = ROOT / "docs" / "RELEASE_MANIFEST_v1.9.md"
    notes = ROOT / "docs" / "RELEASE_NOTES_v1.9.md"
    if not manifest.exists() or not notes.exists():
        raise SystemExit("v1.9 manifest and notes must exist before the zip is built")
    for required in (
        "LICENSE",
        "NOTICE",
        "LICENSING.md",
        "paper/LICENSE",
        "paper/main.tex",
        "paper/main.pdf",
        "docs/ZENODO_PREPARATION.md",
        "prototypes/architecture_alpha_0_4/store.py",
        "prototypes/architecture_alpha_0_4/project.py",
        "prototypes/architecture_alpha_0_4/__init__.py",
        "prototypes/architecture_alpha_0_4/fixture.py",
        "tests/test_architecture_alpha_0_4_indexes.py",
        "benchmarks/alpha_0_4/profile_alpha_0_4.py",
        "benchmarks/alpha_0_4/measurements.csv",
        "benchmarks/alpha_0_4/hardware.csv",
        "benchmarks/alpha_0_4/README.md",
        "benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py",
        "benchmarks/alpha_0_4/measurements_pr4.csv",
        "benchmarks/alpha_0_4/hardware_pr4.csv",
        "docs/ALPHA_0_4_RESOURCE_REVIEW.md",
        "docs/ALPHA_0_4_RESOURCE_OPTIMIZATION.md",
    ):
        if not (ROOT / required).is_file():
            raise SystemExit(f"required member missing {required}")
    pinned_sources = {
        "experiments/E273/result.json": E273_SHA,
        "experiments/E274/result.json": E274_SHA,
        "prototypes/architecture_alpha_0_4/store.py": STORE_SHA,
        "prototypes/architecture_alpha_0_4/project.py": PROJECT_SHA,
        "prototypes/architecture_alpha_0_4/__init__.py": INIT_SHA,
        "prototypes/architecture_alpha_0_4/fixture.py": FIXTURE_SHA,
        "docs/ALPHA_0_4_ENVIRONMENT_STORE_SPEC.md": SPEC_04_SHA,
        "docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md": REVIEW_SHA,
        "docs/ALPHA_0_3_SPEC.md": SPEC_03_SHA,
        "benchmarks/alpha_0_4/profile_alpha_0_4.py": HARNESS_SHA,
        "benchmarks/alpha_0_4/measurements.csv": MEASURE_SHA,
        "benchmarks/alpha_0_4/hardware.csv": HARDWARE_SHA,
        "benchmarks/alpha_0_4/README.md": PR4_README_SHA,
        "benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py": PR4_HARNESS_SHA,
        "benchmarks/alpha_0_4/measurements_pr4.csv": PR4_MEASURE_SHA,
        "benchmarks/alpha_0_4/hardware_pr4.csv": PR4_HARDWARE_SHA,
        "docs/ALPHA_0_4_RESOURCE_REVIEW.md": RESOURCE_SHA,
        "docs/ALPHA_0_4_RESOURCE_OPTIMIZATION.md": OPTIMIZATION_SHA,
    }
    for relative, digest in pinned_sources.items():
        if _sha(ROOT / relative) != digest:
            raise SystemExit(f"{relative} hash changed before packaging")
    historical = ROOT.parent / HISTORICAL_V18
    if not historical.exists() or _sha(historical) != HISTORICAL_V18_SHA:
        raise SystemExit("historical research v1.8 zip is missing or changed")
    _require_closed_archives()
    out_dir = ROOT / "packaging" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / ARCHIVE_NAME
    if bundle.exists() or (ROOT.parent / bundle.name).exists():
        raise SystemExit("v1.9 archive already exists")
    files = [path for path in ROOT.rglob("*") if include(path)]
    _require_pr4_tree(files)
    leaks = []
    payloads: list[tuple[str, bytes]] = []
    for path in sorted(files):
        payload = _payload_for(path)
        relative = path.relative_to(ROOT).as_posix()
        if any(needle in payload for needle in _leak_needles()) or TOKEN_PATTERN.search(payload):
            leaks.append(relative)
        else:
            payloads.append((relative, payload))
    if leaks:
        raise SystemExit("refusing to package files with local paths or token markers: " + ", ".join(leaks))
    manifest_lines = []
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative, payload in payloads:
            digest = hashlib.sha256(payload).hexdigest()
            manifest_lines.append(f"{digest}  {relative}")
            archive.writestr(relative, payload)
        archive.writestr("SHA256SUMS.txt", "\n".join(manifest_lines) + "\n")
    with zipfile.ZipFile(bundle) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"corrupt member {bad}")
        names = set(archive.namelist())
        for required in (
            "docs/RELEASE_MANIFEST_v1.9.md",
            "docs/RELEASE_NOTES_v1.9.md",
            "LICENSE",
            "paper/main.tex",
            "paper/main.pdf",
            "experiments/E264/result.json",
            "experiments/E265/result.json",
            "experiments/E266/result.json",
            "experiments/E267/result.json",
            "experiments/E268/result.json",
            "experiments/E269/result.json",
            "experiments/E270/result.json",
            "experiments/E271/result.json",
            "experiments/E272/result.json",
            "experiments/E273/result.json",
            "experiments/E274/result.json",
            "prototypes/architecture_alpha_0_4/store.py",
            "prototypes/architecture_alpha_0_4/project.py",
            "prototypes/architecture_alpha_0_4/__init__.py",
            "prototypes/architecture_alpha_0_4/fixture.py",
            "tests/test_architecture_alpha_0_4_store.py",
            "tests/test_architecture_alpha_0_4_project.py",
            "tests/test_architecture_alpha_0_4_fixture.py",
            "tests/test_architecture_alpha_0_4_indexes.py",
            "benchmarks/alpha_0_4/profile_alpha_0_4.py",
            "benchmarks/alpha_0_4/measurements.csv",
            "benchmarks/alpha_0_4/hardware.csv",
            "benchmarks/alpha_0_4/README.md",
            "benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py",
            "benchmarks/alpha_0_4/measurements_pr4.csv",
            "benchmarks/alpha_0_4/hardware_pr4.csv",
            "docs/ALPHA_0_4_RESOURCE_REVIEW.md",
            "docs/ALPHA_0_4_RESOURCE_OPTIMIZATION.md",
            "SHA256SUMS.txt",
        ):
            if required not in names:
                raise SystemExit(f"{required} missing from the archive")
        pinned = {
            "experiments/E264/result.json": E264_SHA,
            "experiments/E265/result.json": E265_SHA,
            "experiments/E266/result.json": E266_SHA,
            "experiments/E267/result.json": E267_SHA,
            "experiments/E268/result.json": E268_SHA,
            "experiments/E269/result.json": E269_SHA,
            "experiments/E270/result.json": E270_SHA,
            "experiments/E271/result.json": E271_SHA,
            "experiments/E272/result.json": E272_SHA,
            "experiments/E273/result.json": E273_SHA,
            "experiments/E274/result.json": E274_SHA,
            "prototypes/architecture_alpha_0_4/store.py": STORE_SHA,
            "prototypes/architecture_alpha_0_4/project.py": PROJECT_SHA,
            "prototypes/architecture_alpha_0_4/__init__.py": INIT_SHA,
            "prototypes/architecture_alpha_0_4/fixture.py": FIXTURE_SHA,
            "docs/ALPHA_0_4_ENVIRONMENT_STORE_SPEC.md": SPEC_04_SHA,
            "docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md": REVIEW_SHA,
            "docs/ALPHA_0_3_SPEC.md": SPEC_03_SHA,
            "benchmarks/alpha_0_4/profile_alpha_0_4.py": HARNESS_SHA,
            "benchmarks/alpha_0_4/measurements.csv": MEASURE_SHA,
            "benchmarks/alpha_0_4/hardware.csv": HARDWARE_SHA,
            "benchmarks/alpha_0_4/README.md": PR4_README_SHA,
            "benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py": PR4_HARNESS_SHA,
            "benchmarks/alpha_0_4/measurements_pr4.csv": PR4_MEASURE_SHA,
            "benchmarks/alpha_0_4/hardware_pr4.csv": PR4_HARDWARE_SHA,
            "docs/ALPHA_0_4_RESOURCE_REVIEW.md": RESOURCE_SHA,
            "docs/ALPHA_0_4_RESOURCE_OPTIMIZATION.md": OPTIMIZATION_SHA,
        }
        for relative, digest in pinned.items():
            if hashlib.sha256(archive.read(relative)).hexdigest() != digest:
                raise SystemExit(f"{relative} member hash changed")
        for relative, digest in REDACTED_MEMBERS.items():
            if hashlib.sha256(archive.read(relative)).hexdigest() != digest:
                raise SystemExit(f"redacted member mismatch {relative}")
        if any(name in names for name in FORBIDDEN):
            raise SystemExit("closed archive was nested in v1.9")
        if HISTORICAL_V18 in names:
            raise SystemExit("historical research zip was nested in v1.9")
        index = archive.read("docs/RELEASE_INDEX.md")
        if V17_SHA.encode() not in index or V18_SHA.encode() not in index:
            raise SystemExit("v1.7 or v1.8 digest missing from the release index")
        if b"## v1.9" in index or ARCHIVE_NAME.encode() in index:
            raise SystemExit("v1.9 was written into the release index before this zip closed")
        for info in archive.infolist():
            if info.filename == "SHA256SUMS.txt":
                continue
            actual = hashlib.sha256(archive.read(info)).hexdigest()
            expected = next(line.split("  ", 1)[0] for line in manifest_lines if line.endswith("  " + info.filename))
            if actual != expected:
                raise SystemExit(f"checksum mismatch {info.filename}")
    for relative, digest in ORIGINAL_MEMBERS.items():
        if _sha(ROOT / relative) != digest:
            raise SystemExit(f"original file changed after packaging {relative}")
    digest = _sha(bundle)
    with zipfile.ZipFile(bundle) as archive:
        needle = digest.encode()
        for info in archive.infolist():
            if needle in archive.read(info):
                bundle.unlink()
                raise SystemExit(f"archive digest was inserted into {info.filename}")
        entry_count = len(archive.infolist())
    sidecar = f"{digest}  {bundle.name}\n"
    sidecar_name = "Brain_Inspired_Research_Record_v1.9.sha256"
    sidecar_path = out_dir / sidecar_name
    sidecar_path.write_text(sidecar, encoding="utf-8")
    sibling = ROOT.parent / bundle.name
    shutil.copyfile(bundle, sibling)
    sibling_sidecar = ROOT.parent / sidecar_name
    shutil.copyfile(sidecar_path, sibling_sidecar)
    sidecar_sha = hashlib.sha256(sidecar_path.read_bytes()).hexdigest()
    if hashlib.sha256(sibling_sidecar.read_bytes()).hexdigest() != sidecar_sha:
        raise SystemExit("sidecar copies differ")
    _require_closed_archives()
    if _sha(sibling) != digest:
        raise SystemExit("sibling copy does not match the build")
    if _sha(historical) != HISTORICAL_V18_SHA:
        raise SystemExit("historical research v1.8 zip changed")
    print(
        f"members={len(manifest_lines)} entries={entry_count} bytes={bundle.stat().st_size} "
        f"sha256={digest} sidecar_file_sha256={sidecar_sha}"
    )


if __name__ == "__main__":
    main()
