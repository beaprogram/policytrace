"""Build the public browser edition with a checksum-pinned Python runtime."""
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).parent
VERSION = "0.29.1"
DIGEST = "75d3896539f9fbe664fb711323949ebd0662cd3e8675c1a880a116d6d6597e74"
FILENAME = f"pyodide-core-{VERSION}.tar.bz2"
URL = f"https://github.com/pyodide/pyodide/releases/download/{VERSION}/{FILENAME}"

build = ROOT / "build"
build.mkdir(exist_ok=True)
archive = build / FILENAME
if not archive.exists():
    with urlopen(URL, timeout=35) as response:
        payload = response.read(7_000_000)
    if sha256(payload).hexdigest() != DIGEST:
        raise ValueError("Unexpected Pyodide release checksum")
    archive.write_bytes(payload)
if sha256(archive.read_bytes()).hexdigest() != DIGEST:
    raise ValueError("Cached runtime checksum changed")
with tarfile.open(archive) as package:
    package.extractall(build, filter="data")

site = ROOT / "site"
runtime = site / "runtime"
runtime.mkdir(parents=True, exist_ok=True)
for filename in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
    copyfile(build / "pyodide" / filename, runtime / filename)
copyfile(ROOT / "pyodide.LICENSE", runtime / "LICENSE")
for filename in ("policy.py", "example-library.json", "worker.js"):
    copyfile(ROOT / filename, site / filename)
(site / "index.html").write_text((ROOT / "index.html").read_text().replace('data-runtime="server"', 'data-runtime="browser"'))
print(site)
