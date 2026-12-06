<!-- Copyright 2026 HouHackathon-CHP

 Licensed under the Apache License, Version 2.0 (the "License");
 you may not use this file except in compliance with the License.
 You may obtain a copy of the License at

     http://www.apache.org/licenses/LICENSE-2.0

 Unless required by applicable law or agreed to in writing, software
 distributed under the License is distributed on an "AS IS" BASIS,
 WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 See the License for the specific language governing permissions and
 limitations under the License. -->
# License review — 2026-10-23

Original source in this repository is Apache-2.0. The full license text is included in `LICENSE`; source files carry SPDX headers.

Reviewed direct packages: FastAPI 0.158.1 (MIT), Uvicorn 0.54.0 (BSD-3-Clause), HTTPX 0.28.1 (BSD-3-Clause), python-multipart 0.0.32 (Apache-2.0). All four are OSI-approved license identifiers, and `scripts/check_direct_licenses.py` gates new versions or packages pending review.

This direct-package check does **not** prove every transitive Python dependency or base image component is OSI-approved. The sibling core audit has a `typing_extensions` metadata exception (PSF-2.0) and unresolved image-level provenance. Those remain open for the final submission review. No official iHanoi assets, source code, data or APIs are bundled here.
