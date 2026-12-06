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

# Dữ liệu thật cho mô hình phân loại phản ánh

## Nguồn dữ liệu

Tập huấn luyện dùng hồ sơ thật có quyền sử dụng cho việc huấn luyện và nhãn do cán bộ xác nhận. Ghi lại đơn vị cung cấp, ngày xuất, phạm vi được phép sử dụng và phiên bản của mỗi đợt dữ liệu. Ẩn thông tin định danh cá nhân khỏi mô tả và giữ tệp xuất trong môi trường huấn luyện nội bộ. Các bộ sinh phản ánh trong repo AI phục vụ kiểm thử kỹ thuật.

## Thu nhãn trên OpenCity

- **Khẩn cấp**. Điều phối viên đọc hồ sơ, chọn `high` khi cần xử lý ngay để giảm nguy cơ hoặc gián đoạn đang xảy ra, `normal` khi cần xử lý theo quy trình thông thường, hoặc `low` với đề xuất cải tiến có thể lập kế hoạch. OpenCity lưu lựa chọn, người xác nhận, thời điểm và phiên bản hồ sơ vào `urgency_reviews`. Điểm AI vẫn nằm trong `triage_suggestions`.
- **Trùng lặp**. Điều phối viên xác nhận hai phản ánh mô tả cùng một sự cố đang được xử lý hoặc xác nhận chúng khác sự cố. Hai sự cố ở cùng địa chỉ vẫn có thể độc lập. Khi cả hai phiên bản nội dung được xác nhận, OpenCity ghi một cặp đã sắp thứ tự vào `duplicate_training_reviews`, kèm cả hai phiên bản. Đây là nguồn nhãn dùng cho huấn luyện. Cặp đảo chiều cập nhật cùng một hàng.

Giao diện gửi phiên bản nội dung đang mở. API kiểm tra quyền điều phối, truy cập hồ sơ theo tenant và trả HTTP 409 khi nội dung đã thay đổi. Lúc xuất tập dữ liệu, chỉ chọn phiên bản nội dung khớp với nhãn đã duyệt. Kiểm tra cả những phản ánh chưa từng được AI gợi ý và những cặp dễ nhầm để đánh giá khả năng tìm được sự cố ngoài tập đề xuất hiện tại.

## Xuất manifest cho bộ huấn luyện

Người phụ trách dữ liệu chuẩn bị tệp JSON riêng tư gồm hai mảng.

| Mảng | Các trường |
| --- | --- |
| `sources` | `id`, `provenance_ref`, `training_permission_ref`, `privacy_review_ref`. Các tham chiếu chỉ đến hồ sơ nội bộ đã đối chiếu nguồn, quyền huấn luyện và khử định danh. |
| `reports` | `record_id` và `source_updated_at` từ đúng phiên bản hồ sơ sau khi đối chiếu. Thêm `id` và `source_record_ref` giả danh, `source_id`, `incident_id` đã chuẩn hóa, `split` (`train`, `validation`, `test`) và `text` đã khử định danh. Nếu chủ đề đã được người duyệt xác nhận, thêm `category` và `category_review_ref` theo danh mục 12 chủ đề của bộ huấn luyện. Có thể để `category` bằng `null`. |

Dùng cùng tenant cho tệp chuẩn bị và cơ sở dữ liệu nhãn. Có thể dùng bản sao nhất quán của SQLite để xuất ngoại tuyến.

```sh
python scripts/export_triage_training.py \
  --db /private/routing.sqlite3 --tenant municipal \
  --approved /private/redacted-snapshots.json --output /private/reviewed.json
```

Lệnh chỉ đọc SQLite. Nhãn khẩn và nhãn cặp được ghép khi mã hồ sơ và mọi phiên bản liên quan đều khớp. Manifest chỉ giữ các trường dùng trong huấn luyện và tham chiếu duyệt. Mã hồ sơ gốc và tài khoản cán bộ ở lại trong nguồn đối chiếu. Sau khi xuất, xác thực đủ dữ liệu cho ba tác vụ từ repo `opencity-ai`.

```sh
python training/train_real_triage.py --manifest /private/reviewed.json --validate-only
```

## Đánh giá trước khi chọn mô hình

Chia tập theo mốc thời gian và giữ mọi bản ghi của cùng một sự cố trong cùng một tập. Với tác vụ trùng lặp, chỉ tạo cặp đánh giá trong một tập để hai đầu của cặp thuộc cùng tập. Giữ tập kiểm tra độc lập với chỉnh ngưỡng hoặc chọn mô hình.

So sánh mô hình huấn luyện với luồng hiện tại trên cùng một tập kiểm tra. Đo tỷ lệ phát hiện ca khẩn và số báo khẩn nhầm. Với trùng lặp, đo tỷ lệ cặp trùng đúng trong các gợi ý và số cặp thật bị bỏ sót. Công bố số mẫu theo nhãn và nhóm nguồn cùng với kết quả để có thể kiểm tra lại.
