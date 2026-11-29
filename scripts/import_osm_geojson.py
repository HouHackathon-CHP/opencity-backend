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

import json
from pathlib import Path
import sys

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.repositories import bus_search as repo


def main():
    default_path = Path(__file__).resolve().parents[1] / "data" / "export.geojson"
    target_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path

    if not target_path.exists():
        print(f"Error: Không tìm thấy file dữ liệu GeoJSON tại: {target_path}")
        print("Vui lòng đảm bảo file 'data/export.geojson' đã có sẵn trong thư mục dữ liệu của dự án.")
        sys.exit(1)

    print(f"Reading OpenStreetMap GeoJSON from: {target_path}")
    with open(target_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    print(f"Processing features ({len(data.get('features', []))} elements)...")
    routes_count, stops_count = repo.import_osm_geojson(data, replace_existing=True)

    print(f"Import complete!")
    print(f" - Bus routes imported: {routes_count}")
    print(f" - Bus stops imported:  {stops_count}")


if __name__ == "__main__":
    main()
