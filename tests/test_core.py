import json
from pathlib import Path

import pytest

from aia_research.acquire import AcquisitionError, download_file
from aia_research.hashing import sha256_bytes, sha256_file
from aia_research.manifest import load_manifest, validate_manifest
from aia_research.schemautil import validate

ROOT = Path(__file__).resolve().parents[1]


def test_manifest_v02_matches() -> None:
    manifest = load_manifest(
        ROOT / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.csv",
        ROOT / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.json",
    )
    assert validate_manifest(manifest) == []
    assert manifest.as_of == "2026-12-24"


def test_sha256_known() -> None:
    assert sha256_bytes(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_envelope_command_requires_idempotency() -> None:
    bad = {
        "protocol_version": "0.1",
        "message_id": "m1",
        "kind": "command",
        "message_type": "Ping",
        "schema_version": "0.1",
        "producer_id": "tester",
        "created_at": "2026-12-24T00:00:00+00:00",
        "payload": {},
    }
    assert validate("cognitive-envelope.schema.json", bad)


def test_download_size_cap(tmp_path: Path) -> None:
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b"x" * 1000
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/blob"
    try:
        with pytest.raises(AcquisitionError):
            download_file(url, tmp_path / "blob.bin", timeout_s=10, max_bytes=50)
        assert not (tmp_path / "blob.bin").exists()
    finally:
        server.shutdown()


def test_download_and_hash(tmp_path: Path) -> None:
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    payload = b"local-bytes"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, fmt, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/blob"
    try:
        record = download_file(url, tmp_path / "blob.bin", timeout_s=10, max_bytes=100)
    finally:
        server.shutdown()
    assert record["sha256"] == sha256_file(tmp_path / "blob.bin")
    assert record["bytes"] == len(payload)
    assert json.loads(json.dumps(record))
