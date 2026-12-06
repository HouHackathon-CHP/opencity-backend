# Copyright 2026 HouHackathon-CHP
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Gate direct dependencies by reviewed version and OSI-approved license metadata."""

import re
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = {
    "fastapi": ("0.158.1", "MIT"),
    "uvicorn": ("0.54.0", "BSD-3-Clause"),
    "httpx": ("0.28.1", "BSD-3-Clause"),
    "python-multipart": ("0.0.32", "Apache-2.0"),
    "Pillow": ("12.2.0", "MIT-CMU"),
}
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s#]+)$")


def main():
    found = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        match = PIN.fullmatch(line.strip())
        if not match:
            raise SystemExit(f"Unpinned requirement: {line}")
        found[match[1]] = match[2]
    if found.keys() != REVIEWED.keys():
        raise SystemExit("Dependency list changed; update the license review")
    for name, (version, license_id) in REVIEWED.items():
        package = distribution(name)
        observed = package.metadata.get("License-Expression") or package.metadata.get("License")
        if package.version != version or found[name] != version or observed != license_id:
            raise SystemExit(f"Review {name}: expected {version} / {license_id}; got {package.version} / {observed}")
    print(f"PASS: {len(REVIEWED)} direct Python dependencies match reviewed OSI-approved licenses")


if __name__ == "__main__":
    main()
