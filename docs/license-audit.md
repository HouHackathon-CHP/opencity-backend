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

# License review — 2026-12-06

Original source in this repository is Apache-2.0. The full license text is included in `LICENSE`; source files carry SPDX headers.

Reviewed direct packages include FastAPI 0.158.1 (MIT), Uvicorn 0.54.0 (BSD-3-Clause), HTTPX 0.28.1 (BSD-3-Clause), python-multipart 0.0.32 (Apache-2.0), and Pillow 12.2.0 (MIT-CMU). The license gate verifies the exact upstream identifier for each distribution. [Pillow license](https://github.com/python-pillow/Pillow/blob/12.2.0/LICENSE) · [OSI approval of MIT-CMU](https://opensource.org/license/mit-cmu).

The evaluation includes Qwen3.8-27B with IQ3_M weights and a BF16 vision projector. The upstream model and the GGUF conversion both declare Apache-2.0. The tested GGUF snapshot is `7af3b8fef254c9246345e0aa6dfc5ea8b5c45f02`, and the archived upstream license comes from `37561816e66b5b9153b1b64c10968c18c1e6f4a0`. [Upstream Qwen model](https://huggingface.co/Qwen/Qwen3.8-27B) · [Qtum Foundation conversion](https://huggingface.co/qtum/Qwen3.8-27B-GGUF).

The Qwen3-VL-2B-Instruct baseline uses Q4_K_M weights and a Q8_0 vision projector. Its upstream license is Apache-2.0. The technical report identifies Qwen3 and SigLIP 2 as the text and vision foundations. [Pinned GGUF snapshot](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503) · [Upstream license](https://github.com/QwenLM/Qwen3-VL/blob/main/LICENSE) · [Technical report](https://arxiv.org/html/2511.21631v1).

The optional GPU profile uses Qwen3.5-9B Q8_0 with a F16 vision projector. Apache-2.0 is declared by both Qwen and the GGUF publisher. The source package contains the fetcher and expected hashes. Evidence here covers the distributed model files. [Pinned upstream license](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/LICENSE) · [Unsloth conversion](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF).

The server uses the official llama.cpp image. Its source is MIT. CUDA components in the optional GPU runtime have separate NVIDIA terms. The default source build runs the CPU services. [Pinned llama.cpp license](https://github.com/ggml-org/llama.cpp/blob/a105b192467c08611c1a00aec4f322bb947275ee/LICENSE) · [NVIDIA CUDA terms](https://docs.nvidia.com/cuda/eula/index.html) · [Photo check weights and runtime settings](photo-check.md).

The bundled geographic extracts carry their ODbL or upstream MIT notices. WAQI is an optional external data service. Its terms restrict redistribution of cached readings and require credit to both WAQI and the originating agency. Use operator-entered demo values for an open-source showcase and leave WAQI unconfigured in the demo database. [Bundled data inventory](../data/README.md) · [WAQI terms](https://aqicn.org/api/tos/).

This direct-package check does **not** prove every transitive Python dependency or base image component is OSI-approved. The sibling core audit has a `typing_extensions` metadata exception (PSF-2.0) and unresolved image-level provenance. Those remain open for the final submission review. No official iHanoi assets, source code, data or APIs are bundled here.
