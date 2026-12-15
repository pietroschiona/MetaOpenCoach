"""Unit/integration di writeDb nel server generato.

Verifica il contratto atomico: scrittura su ``database.json.tmp``, fsync,
rename, nessun file temporaneo lasciato indietro, contenuto cifrato valido.
Verifica anche che un errore di scrittura venga propagato al chiamante invece
di essere inghiottito.
"""

from __future__ import annotations

import json
import os
import socket
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"
STATE_FILES = ("database.json", "database.json.tmp", "auth.json", "sessions.json")

SUCCESS_SCRIPT = r"""
const fs = require('fs');
const { writeDb, readDb } = require('./server.js');
const dek = Buffer.alloc(32, 7);
const data = { settings: { apiKey: 'k' }, users: [{ id: 'unit' }], analytics: {} };
(async () => {
  await writeDb(data, dek);
  const back = await readDb(dek);
  if (!back.users || back.users[0].id !== 'unit') throw new Error('roundtrip mismatch');
  if (fs.existsSync('database.json.tmp')) throw new Error('database.json.tmp left behind');
  console.log(JSON.stringify({ ok: true }));
  process.exit(0);
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""

FAILURE_SCRIPT = r"""
const { writeDb } = require('./server.js');
writeDb({ users: [] }, Buffer.alloc(32, 7))
  .then(() => {
    console.error('write unexpectedly succeeded');
    process.exit(1);
  })
  .catch((error) => {
    console.log('REJECTED: ' + (error && error.message));
    process.exit(0);
  });
"""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _clean(app: Path) -> None:
    for name in STATE_FILES:
        (app / name).unlink(missing_ok=True)


def _run_node(app: Path, source: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["NODE_PATH"] = str(NODE_MODULES)
    env["METAOPENCOACH_NO_LISTEN"] = "1"
    env["PORT"] = str(free_port())
    return subprocess.run(
        ["node", "-e", source],
        cwd=str(app),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_write_db_is_atomic_and_roundtrips(generated):
    app, _ = generated
    _clean(app)

    result = _run_node(app, SUCCESS_SCRIPT)
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"

    db_path = app / "database.json"
    assert db_path.exists()
    payload = json.loads(db_path.read_text(encoding="utf-8"))
    assert {"iv", "data", "authTag"} <= payload.keys()
    bytes.fromhex(payload["iv"])
    bytes.fromhex(payload["authTag"])
    assert "unit" not in db_path.read_text(encoding="utf-8")
    assert not (app / "database.json.tmp").exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignora i permessi della directory")
def test_write_db_propagates_failure(generated):
    app, _ = generated
    _clean(app)

    first = _run_node(app, SUCCESS_SCRIPT)
    assert first.returncode == 0, f"stdout:\n{first.stdout}\nstderr:\n{first.stderr}"

    db_path = app / "database.json"
    baseline = db_path.read_bytes()
    original_mode = stat.S_IMODE(app.stat().st_mode)
    os.chmod(app, 0o555)
    try:
        failed = _run_node(app, FAILURE_SCRIPT)
        assert failed.returncode == 0, f"stdout:\n{failed.stdout}\nstderr:\n{failed.stderr}"
        assert "REJECTED" in failed.stdout
        assert db_path.read_bytes() == baseline, "database modificato nonostante l'errore"
        assert not (app / "database.json.tmp").exists(), "file temporaneo rimasto indietro"
    finally:
        os.chmod(app, original_mode)
