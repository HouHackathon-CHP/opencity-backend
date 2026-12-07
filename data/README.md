<!-- SPDX-FileCopyrightText: 2026 HouHackathon-CHP
     SPDX-License-Identifier: Apache-2.0 -->

# Nguồn và giấy phép dữ liệu mẫu

| Tệp | Nguồn | Giấy phép dữ liệu |
| --- | --- | --- |
| `bus_osm.geojson` | Ảnh chụp tuyến và điểm dừng OpenStreetMap ngày 11/11/2026 | ODbL-1.0 |
| `facilities_osm.geojson`, `tourism_osm.geojson`, `parking_osm.geojson` | Trích xuất POI từ OpenStreetMap tại Hà Nội | ODbL-1.0 |
| `parking_footprints.geojson` | Hình học của các điểm đỗ xe dựa trên dữ liệu OpenStreetMap | ODbL-1.0 |
| `wards_boundaries.geojson` | Ranh giới từ [Vietnamese Provinces Database](https://github.com/thanglequoc/vietnamese-provinces-database) qua script xử lý của dự án | [Thông báo MIT của upstream](LICENSE-wards-MIT.txt) |

Ghi công: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
Các tệp dữ liệu OSM kèm bản nguồn có thể tải lại tại đây theo
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Các bảng dữ liệu mẫu độc lập với giấy phép Apache-2.0 áp dụng cho mã backend.

Script tạo dữ liệu phường bổ sung số điện thoại, địa chỉ, giờ mở cửa và ước tính
dân số cho mục đích minh họa. Dùng các trường này như dữ liệu demo. Các ảnh chụp
OSM mô tả trạng thái tại thời điểm trích xuất.
