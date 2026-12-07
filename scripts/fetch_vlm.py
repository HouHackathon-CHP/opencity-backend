# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
"""Populate the Compose volume with the pinned OpenCity vision model."""

import fcntl
import hashlib
from http.client import IncompleteRead
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

SOURCE = "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5"
FILES = {
    "Qwen3.5-9B-Q8_0.gguf": (9527502048, "809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4"),
    "mmproj-F16.gguf": (918166080, "f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f"),
}


def verified(path: Path, size: int, sha256: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as model:
        return hashlib.file_digest(model, "sha256").hexdigest() == sha256


def fetch(directory: Path, name: str, size: int, sha256: str) -> None:
    target = directory / name
    if verified(target, size, sha256):
        print(f"Verified {name}", flush=True)
        return

    partial = directory / f"{name}.part"
    for attempt in range(5):
        try:
            offset = partial.stat().st_size if partial.exists() else 0
            if offset > size:
                partial.unlink()
                offset = 0
            if offset < size:
                headers = {"User-Agent": "OpenCity-model-download/1.0"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                print(f"Downloading {name} from byte {offset}", flush=True)
                with urlopen(Request(f"{SOURCE}/{name}", headers=headers), timeout=90) as response:
                    append = response.status == 206
                    if append and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                        raise OSError(f"Unexpected HTTP range for {name}")
                    with partial.open("ab" if append else "wb") as output:
                        received = offset if append else 0
                        while chunk := response.read(1024 * 1024):
                            received += len(chunk)
                            if received > size:
                                raise OSError(f"Unexpected download size for {name}")
                            output.write(chunk)
            if verified(partial, size, sha256):
                partial.replace(target)
                print(f"Verified {name}", flush=True)
                return
            if partial.stat().st_size == size:
                partial.unlink()
            raise OSError(f"Size or SHA-256 mismatch for {name}")
        except (OSError, IncompleteRead) as error:
            if attempt == 4:
                raise
            print(f"Retrying {name}: {error}", flush=True)
            time.sleep(2 ** attempt)


def main(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".download.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for name, (size, sha256) in FILES.items():
            fetch(directory, name, size, sha256)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
