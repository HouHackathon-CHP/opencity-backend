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

# Đối chiếu ảnh với nội dung phản ánh

OpenCity chạy kiểm tra ảnh ở nền sau khi lưu hồ sơ. Qwen mô tả ảnh trước, sau đó đối chiếu phần quan sát với nội dung phản ánh. Trang chi tiết cho biết ảnh hỗ trợ sự cố chính, ảnh lệch nội dung hoặc chưa đủ căn cứ, kèm các dấu hiệu nhìn thấy. Ví dụ, xe lật và kính vỡ hỗ trợ mô tả tai nạn giao thông dù ảnh chỉ cho thấy một phần hiện trường. Hồ sơ cũ có ảnh hỗ trợ kiểm tra theo yêu cầu. Cán bộ có thể dùng cảnh báo ảnh lệch nội dung khi xem xét hồ sơ.

## Kiểm tra nội dung trước khi tiếp nhận

Khi cấu hình dịch vụ Qwen, backend kiểm tra tiêu đề và mô tả trước khi tạo hồ sơ. Nội dung rõ ràng chỉ là gõ thử, trêu đùa hoặc quảng cáo bị trả `422` để người gửi bổ sung sự việc. Phản ánh còn mơ hồ, ngắn hoặc không dấu vẫn được tiếp nhận. Khi Qwen đang bận, lỗi hoặc vượt quá sáu giây, hồ sơ tiếp tục đi qua luồng nghiệp vụ thông thường. Cảnh báo ảnh lệch nội dung chỉ xuất hiện trong chi tiết phản ánh.

## Trọng số và giấy phép

Đối chiếu SHA-256 của trọng số và bộ mã hóa ảnh trước khi chạy. Các tệp dưới đây đã được kiểm tra trên máy chủ.

### Qwen3.5-9B Q8_0

Trọng số và bản GGUF công bố theo Apache-2.0. Bản GGUF được kiểm thử ở revision `3885219b6810b007914f3a7950a8d1b469d598a5`. [Giấy phép upstream tại revision đã xác minh](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/LICENSE) · [Model card bản GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF).

| Tệp | SHA-256 |
| --- | --- |
| `Qwen3.5-9B-Q8_0.gguf` | `809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4` |
| `mmproj-F16.gguf` | `f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f` |

### Qwen3.8-27B IQ3_M

Trọng số upstream và bản GGUF công bố theo Apache-2.0. Dùng gói GGUF tại revision `7af3b8fef254c9246345e0aa6dfc5ea8b5c45f02`. Bản ghi kiểm thử lưu bản sao giấy phép từ Qwen tại revision `37561816e66b5b9153b1b64c10968c18c1e6f4a0`. [Model card Qwen](https://huggingface.co/Qwen/Qwen3.8-27B) · [Model card bản GGUF](https://huggingface.co/qtum/Qwen3.8-27B-GGUF).

| Tệp | SHA-256 |
| --- | --- |
| `Qwen3.8-27B-IQ3_M.gguf` | `63349ad9ccab38034df8a2dbdb76dbc9f580cee075d900894c0364ec9c3ab13f` |
| `mmproj-Qwen3.8-27B-BF16.gguf` | `bc4a8f1068b94f98229608641de79983fc31993888bdb8a98b2cfaec0f79f3b0` |

### Qwen3-VL-2B Instruct Q4_K_M

Tải hai tệp từ [Qwen chính chủ, revision 52d6c8ffea26cc873ac5ad116f8631268d7eb503](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503).

| Tệp | SHA-256 |
| --- | --- |
| `Qwen3VL-2B-Instruct-Q4_K_M.gguf` | `089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae` |
| `mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf` | `f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82` |

Giữ model card, ghi công Qwen và [Apache-2.0 upstream](https://github.com/QwenLM/Qwen3-VL/blob/main/LICENSE) cùng bản sao các tệp mô hình. llama.cpp dùng [MIT](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE). Gói chạy NVIDIA trên máy chủ có giấy phép riêng. Bản mã nguồn dự thi lấy trọng số và runtime từ upstream. Ảnh suy luận được nạp từ kho hồ sơ nội bộ và gửi dưới dạng JPEG đã giảm kích thước, bỏ metadata.

## Tự chọn GPU hoặc CPU

Từ `opencity-backend` trên máy chủ Linux có Docker Compose 2.24.4 trở lên, chạy `bash scripts/start.sh -d` để khởi động toàn bộ OpenCity. Script dò thiết bị trước khi chạy Compose. Khi có từ hai GPU NVIDIA, script dùng GPU thứ hai, tương ứng GPU 1 trên máy demo. Khi chỉ có một GPU, nó dùng GPU đó. Nếu không thấy GPU NVIDIA, E5, PhoWhisper, VieNeu Nano và Qwen đều chạy trên CPU. Chạy `bash scripts/start.sh --detect-only` để xem lựa chọn trước khi khởi động.

Chế độ CPU của toàn bộ stack tải cùng bản Qwen3.5-9B và cần đủ RAM cho trọng số cùng các dịch vụ khác. Backend cho phép thời gian suy luận ảnh dài hơn trong chế độ này. [llama.cpp CPU b13004](https://github.com/ggml-org/llama.cpp/releases/tag/b13004).

## Chọn GPU thủ công với Docker Compose

Trong thư mục `opencity-backend`, thêm các dòng sau vào tệp `.env` cục bộ. Chọn số thiết bị hoặc UUID phù hợp. Máy demo dùng GPU 1.

```dotenv
OPENCITY_AI_MODE=cuda
OPENCITY_VLM_DEVICE=1
```

Chạy `docker compose up` để khởi động E5, PhoWhisper, VieNeu-TTS Nano và Qwen cùng dự án. Cấu hình này cần Docker Compose 2.24.4+, NVIDIA Container Toolkit, driver dòng R580 trở lên và GPU đủ bộ nhớ. OpenCity đợi các worker AI sẵn sàng rồi mới khởi động backend. Lần đầu, dịch vụ chuẩn bị tải khoảng 10,45 GB trọng số Qwen vào volume và kiểm tra SHA-256. Có thể dùng lại trọng số bằng cách đặt `OPENCITY_VLM_MODELS` thành đường dẫn tuyệt đối tới thư mục chứa hai tệp.

E5 và VieNeu dùng ONNX Runtime CUDA. PhoWhisper dùng PyTorch CUDA. Các bước xử lý WAV, chữ, âm vị và quy tắc xếp hạng chạy trên CPU. Nếu cần chọn thiết bị AI khác với VLM, có thể đặt `OPENCITY_AI_GPU_DEVICE` thành số thiết bị hoặc UUID.

Worker dùng mạng Compose nội bộ. Cấu hình dùng image llama.cpp đã ghim digest. Có thể chọn image runtime khác với `OPENCITY_VLM_IMAGE`.

Các mặc định dưới đây khớp với cấu hình Qwen3.5-9B đã kiểm thử. Cấu hình đưa toàn bộ lớp lên GPU, dùng context 4096 token và xử lý một yêu cầu suy luận tại một thời điểm.

```dotenv
OPENCITY_VLM_WEIGHTS_FILE=Qwen3.5-9B-Q8_0.gguf
OPENCITY_VLM_PROJECTOR_FILE=mmproj-F16.gguf
OPENCITY_VLM_MODEL_REVISION=3885219b6810b007914f3a7950a8d1b469d598a5
OPENCITY_VLM_GPU_LAYERS=99
```

Chi tiết hồ sơ trả `photo_check_enabled` và `photo_check` khi tính năng được bật và hồ sơ có ảnh. Người đang có quyền xem hồ sơ có thể gọi `POST /reports/{id}/photo-check` để kiểm tra ảnh có sẵn hoặc thử lại. Hồ sơ cùng tenant và ảnh–mô tả đã có kết quả được dùng lại. Khi dịch vụ bận hoặc trả dữ liệu sai định dạng, giao diện hiển thị tình trạng thử lại. Điểm chất lượng đo trên các cặp đã gán nhãn nghiệp vụ cần được báo riêng với kết quả thử tích hợp.

## Phiên bản đã kiểm thử ngày 06/12/2026

- Runtime `ghcr.io/ggml-org/llama.cpp@sha256:17fc3f82732424c3c12f015838fdfa1ddf3b61340e11c15872a8685364362df8`, từ [mã nguồn llama.cpp a105b19](https://github.com/ggml-org/llama.cpp/tree/a105b192467c08611c1a00aec4f322bb947275ee).
- Qwen3.5-9B với prompt đối chiếu tiếng Việt đạt 21/24, Macro-F1 0,875 và p95 1,402 giây. Worker dành 9.416 MiB khi sẵn sàng trên RTX 5060 Ti. Bộ thử gồm tám ảnh công khai và mô tả tiếng Việt do người kiểm thử viết.
- Khi chạy cùng E5, PhoWhisper và VieNeu Nano trên GPU 1, lượt kiểm tra API OpenCity ghi nhận đỉnh 10.948 MiB VRAM toàn GPU. Cả phân tích văn bản, nhận dạng giọng nói, tạo WAV và gửi ảnh đều trả kết quả. Phép đo dùng một lượt suy luận cho từng tác vụ.
- [Danh sách 24 cặp và nhãn](photo-check-evaluation/manifest.json) do nhóm soạn theo Apache-2.0. [Danh mục ảnh](photo-check-evaluation/sources.json) ghi tên tác giả, link tệp gốc và giấy phép của từng ảnh Wikimedia Commons. Tải ảnh theo tên tệp trong danh mục, đặt cạnh manifest, rồi chạy `python scripts/benchmark_photo_check.py docs/photo-check-evaluation/manifest.json --model qwen3.5-9b` trong môi trường backend có `VLM_URL` nội bộ. Các ảnh vẫn mang giấy phép CC BY hoặc CC BY-SA như nguồn ghi.
- Smoke test chạy cả ba trạng thái với ảnh [mặt đường hỏng, Frankie Fouganthin, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Pothole_in_an_asphalt_pavement.jpg) và [đèn đường, SAF1999, CC BY 4.0](https://commons.wikimedia.org/wiki/File:Street_Lamp.jpg). Ảnh mẫu được dùng trong kiểm thử trên máy chủ và không nằm trong repo.
