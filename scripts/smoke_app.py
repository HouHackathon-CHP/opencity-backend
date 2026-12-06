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

"""Exercise the OpenCity API via the running DX-OS gateway and local demo users."""

import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from demo_accounts import credentials
from provision_roles import provision


ROOT = Path(__file__).resolve().parents[2]
GATEWAY = "http://127.0.0.1:8000"
IDENTITY = "http://127.0.0.1:8081"


def env_values():
    result = {}
    for line in (ROOT / "dxos-core" / ".env").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            result[key] = value
    return result


def send(method, url, *, token=None, body=None, content_type=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=30) as response:
            content = response.read()
            return response.status, json.loads(content) if "json" in response.headers.get("Content-Type", "") else content
    except HTTPError as error:
        content = error.read()
        return error.code, json.loads(content) if "json" in error.headers.get("Content-Type", "") else content


def token(username, password):
    form = urlencode({"grant_type": "password", "client_id": "dxos-cli", "username": username, "password": password}).encode()
    status, result = send("POST", f"{IDENTITY}/realms/dxos/protocol/openid-connect/token", body=form, content_type="application/x-www-form-urlencoded")
    assert status == 200, f"Token request returned {status}"
    return result["access_token"]


def multipart(fields, photo):
    boundary = f"----opencity-{uuid4().hex}"
    parts = []
    for key, value in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"sample.png\"\r\nContent-Type: image/png\r\n\r\n".encode() + photo + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def require(actual, expected, result):
    assert actual == expected, f"Expected HTTP {expected}, got {actual}: {result}"
    return result


def post_json(url, auth, payload):
    return send("POST", url, token=auth, body=json.dumps(payload).encode(), content_type="application/json")


def main():
    provision()
    values = env_values()
    citizen = token(values.get("DEMO_CITIZEN_USERNAME", "dxos-citizen"), values["DEMO_CITIZEN_PASSWORD"])
    dispatcher = token(*credentials(values, "DISPATCHER"))
    reports_operator = token(*credentials(values, "REPORTS"))
    environment_operator = token(*credentials(values, "REPORTS_ENVIRONMENT"))
    bulletins_operator = token(*credentials(values, "BULLETINS"))
    surveys_operator = token(*credentials(values, "SURVEYS"))
    appointments_operator = token(*credentials(values, "APPOINTMENTS"))
    business_operator = token(*credentials(values, "BUSINESS_FEEDBACK"))
    hotlines_operator = token(*credentials(values, "HOTLINES"))
    outsider = token(values.get("DEMO_OUTSIDER_USERNAME", "dxos-outsider"), values["DEMO_OUTSIDER_PASSWORD"])
    status, result = send("GET", f"{GATEWAY}/api/opencity/reports")
    require(status, 401, result)  # no token
    for user_token, expected, unit, dispatch in ((dispatcher, ["reports"], None, True),
                                                 (reports_operator, ["reports"], "infrastructure", False),
                                                 (environment_operator, ["reports"], "environment", False),
                                                 (bulletins_operator, ["bulletins"], None, False),
                                                 (surveys_operator, ["surveys"], None, False),
                                                 (appointments_operator, ["appointments"], None, False),
                                                 (business_operator, ["business_feedback"], None, False),
                                                 (hotlines_operator, ["hotlines"], None, False)):
        status, capabilities = send("GET", f"{GATEWAY}/api/opencity/me/capabilities", token=user_token)
        require(status, 200, capabilities)
        assert capabilities["management"] == expected
        assert capabilities["report_unit"] == unit
        assert capabilities["report_dispatcher"] is dispatch
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9xVzgAAAAASUVORK5CYII=")
    body, content_type = multipart({
        "title": "Đèn đường hỏng ở ngõ thử nghiệm",
        "description": "Đèn không sáng trong nhiều buổi tối, cần kiểm tra và sửa chữa.",
        "category": "Chiếu sáng", "address": "Ngõ thử nghiệm số 1",
        "latitude": "21.0285", "longitude": "105.8542",
    }, png)
    status, created = send("POST", f"{GATEWAY}/api/opencity/reports", token=citizen, body=body, content_type=content_type)
    require(status, 201, created)
    assert created["state"] == "submitted" and len(created["attachment_ids"]) == 1 and not created["warnings"]
    report_id = created["id"]
    status, dispatcher_notices = send("GET", f"{GATEWAY}/api/opencity/notifications", token=dispatcher)
    require(status, 200, dispatcher_notices)
    assert any(item["report_id"] == report_id and item["kind"] == "new_report"
               for item in dispatcher_notices)
    status, detail = send("GET", f"{GATEWAY}/api/opencity/reports/{report_id}", token=citizen)
    require(status, 200, detail)
    assert detail["history"][0]["action"] == "start"
    status, photo_content = send("GET", f"{GATEWAY}/api/opencity/reports/{report_id}/attachments/{created['attachment_ids'][0]}", token=citizen)
    require(status, 200, photo_content)
    assert photo_content == png
    status, result = send("GET", f"{GATEWAY}/api/opencity/reports/{report_id}", token=reports_operator)
    require(status, 404, result)  # New reports enter the dispatcher inbox first.
    environment_body, environment_type = multipart({
        "title": "Rác thải tồn đọng tại điểm thử nghiệm",
        "description": "Điểm tập kết cần được kiểm tra và xử lý trong môi trường thử nghiệm.",
        "category": "Môi trường", "address": "Khu thử nghiệm số 2",
    }, png)
    status, environment_case = send("POST", f"{GATEWAY}/api/opencity/reports", token=citizen,
                                    body=environment_body, content_type=environment_type)
    require(status, 201, environment_case)
    status, infra_list = send("GET", f"{GATEWAY}/api/opencity/reports", token=reports_operator)
    require(status, 200, infra_list)
    assert report_id not in {item["id"] for item in infra_list}
    status, env_list = send("GET", f"{GATEWAY}/api/opencity/reports", token=environment_operator)
    require(status, 200, env_list)
    assert environment_case["id"] not in {item["id"] for item in env_list}
    due = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    route = f"{GATEWAY}/api/opencity/reports/{report_id}"
    status, denied = post_json(f"{route}/dispatch", reports_operator,
                               {"unit_id": "infrastructure", "due_at": due, "note": "Kiểm tra chiếu sáng"})
    require(status, 403, denied)
    status, assigned = post_json(f"{route}/dispatch", dispatcher,
                                 {"unit_id": "infrastructure", "due_at": due, "note": "Kiểm tra chiếu sáng"})
    require(status, 200, assigned)
    assert assigned["state"] == "assigned" and assigned["assigned_unit"] == "infrastructure"
    status, citizen_notices = send("GET", f"{GATEWAY}/api/opencity/notifications", token=citizen)
    require(status, 200, citizen_notices)
    notice = next(item for item in citizen_notices if item["report_id"] == report_id and item["kind"] == "assigned")
    status, denied = send("POST", f"{GATEWAY}/api/opencity/notifications/{notice['id']}/read", token=outsider)
    require(status, 404, denied)
    status, marked = send("POST", f"{GATEWAY}/api/opencity/notifications/{notice['id']}/read", token=citizen)
    require(status, 200, marked)
    assert marked["read_at"]
    status, assigned_env = post_json(
        f"{GATEWAY}/api/opencity/reports/{environment_case['id']}/dispatch", dispatcher,
        {"unit_id": "environment", "due_at": due, "note": "Kiểm tra điểm tập kết"})
    require(status, 200, assigned_env)
    status, infra_list = send("GET", f"{GATEWAY}/api/opencity/reports", token=reports_operator)
    require(status, 200, infra_list)
    assert report_id in {item["id"] for item in infra_list} and environment_case["id"] not in {item["id"] for item in infra_list}
    status, env_list = send("GET", f"{GATEWAY}/api/opencity/reports", token=environment_operator)
    require(status, 200, env_list)
    assert environment_case["id"] in {item["id"] for item in env_list} and report_id not in {item["id"] for item in env_list}
    status, denied = send("POST", f"{route}/actions/resolve", token=reports_operator)
    require(status, 409, denied)  # The unit must accept its assignment.
    status, accepted = send("POST", f"{route}/accept", token=reports_operator)
    require(status, 200, accepted)
    status, progress = post_json(f"{route}/progress", reports_operator,
                                 {"note": "Đã kiểm tra tủ điện tại hiện trường"})
    require(status, 200, progress)
    status, requested = post_json(f"{route}/transfer-request", reports_operator,
                                  {"unit_id": "environment", "reason": "Cần xử lý liên đơn vị"})
    require(status, 200, requested)
    assert requested["pending_unit"] == "environment"
    status, moved = post_json(f"{route}/dispatch", dispatcher,
                              {"unit_id": "environment", "due_at": due, "note": "Duyệt chuyển đơn vị"})
    require(status, 200, moved)
    status, denied = send("GET", route, token=reports_operator)
    require(status, 404, denied)
    status, old_unit_notices = send("GET", f"{GATEWAY}/api/opencity/notifications", token=reports_operator)
    require(status, 200, old_unit_notices)
    assert report_id not in {item["report_id"] for item in old_unit_notices}
    status, accepted = send("POST", f"{route}/accept", token=environment_operator)
    require(status, 200, accepted)
    status, resolved = send("POST", f"{route}/actions/resolve", token=environment_operator)
    require(status, 200, resolved)
    assert resolved["state"] == "resolved"
    status, result = send("GET", f"{GATEWAY}/api/data/records", token=reports_operator)
    require(status, 200, result)
    assert report_id not in {item["id"] for item in result}
    status, result = send("GET", f"{GATEWAY}/api/opencity/reports/{report_id}", token=outsider)
    require(status, 404, result)
    status, other_list = send("GET", f"{GATEWAY}/api/opencity/reports", token=outsider)
    require(status, 200, other_list)
    assert report_id not in {item["id"] for item in other_list}
    status, finished = send("GET", f"{GATEWAY}/api/opencity/reports/{report_id}", token=citizen)
    require(status, 200, finished)
    assert finished["state"] == "resolved"
    assert {"assigned", "accepted", "progress", "transfer_requested", "reassigned", "resolved"} <= {
        item["action"] for item in finished["history"]}
    status, bulletins = send("GET", f"{GATEWAY}/api/opencity/bulletins", token=citizen)
    require(status, 200, bulletins)
    sample_title = "[DEMO] Cảnh báo thử nghiệm khu vực trung tâm"
    if not any(item["title"] == sample_title for item in bulletins):
        sample = {
            "category": "alert", "title": sample_title,
            "summary": "Đây là dữ liệu minh họa để kiểm tra bản đồ và màn cảnh báo OpenCity.",
            "body": "Bản tin này chỉ dùng trong môi trường phát triển. Không phải thông báo chính thức của cơ quan nhà nước.",
            "area": "Hà Nội (mô phỏng)", "latitude": 21.0285, "longitude": 105.8542,
        }
        status, rejected = send(
            "POST", f"{GATEWAY}/api/opencity/bulletins", token=citizen,
            body=json.dumps(sample).encode(), content_type="application/json",
        )
        require(status, 403, rejected)
        status, created_bulletin = send(
            "POST", f"{GATEWAY}/api/opencity/bulletins", token=bulletins_operator,
            body=json.dumps(sample).encode(), content_type="application/json",
        )
        require(status, 201, created_bulletin)
        status, hidden = send(
            "GET", f"{GATEWAY}/api/opencity/bulletins/{created_bulletin['id']}", token=outsider,
        )
        require(status, 404, hidden)
    news_title = "[DEMO] Bản tin cộng đồng OpenCity"
    if not any(item["title"] == news_title for item in bulletins):
        sample_news = {
            "category": "news", "title": news_title,
            "summary": "Bản tin mẫu để kiểm tra mục Tin tức trong ứng dụng công dân.",
            "body": "Đây là nội dung minh họa trong môi trường phát triển, không phải thông báo chính thức. Đơn vị vận hành có thể đăng bản tin thật qua API backend.",
            "area": "Hà Nội (mô phỏng)",
        }
        status, created_news = send(
            "POST", f"{GATEWAY}/api/opencity/bulletins", token=bulletins_operator,
            body=json.dumps(sample_news).encode(), content_type="application/json",
        )
        require(status, 201, created_news)
    status, surveys = send("GET", f"{GATEWAY}/api/opencity/surveys", token=citizen)
    require(status, 200, surveys)
    survey_title = "[DEMO] Ưu tiên cải thiện không gian công cộng"
    demo_survey = next((item for item in surveys if item["title"] == survey_title), None)
    if demo_survey is None:
        sample_survey = {
            "title": survey_title,
            "description": "Khảo sát minh họa để thử tính năng bình chọn; không phải cuộc lấy ý kiến chính thức.",
            "options": ["Thêm cây xanh", "Cải thiện chiếu sáng", "Bổ sung ghế nghỉ"],
        }
        status, rejected = send("POST", f"{GATEWAY}/api/opencity/surveys", token=citizen,
                                body=json.dumps(sample_survey).encode(), content_type="application/json")
        require(status, 403, rejected)
        status, demo_survey = send("POST", f"{GATEWAY}/api/opencity/surveys", token=surveys_operator,
                                   body=json.dumps(sample_survey).encode(), content_type="application/json")
        require(status, 201, demo_survey)
    survey_id = demo_survey["id"]
    status, hidden = send("GET", f"{GATEWAY}/api/opencity/surveys/{survey_id}", token=outsider)
    require(status, 404, hidden)
    status, detail = send("GET", f"{GATEWAY}/api/opencity/surveys/{survey_id}", token=citizen)
    require(status, 200, detail)
    assert detail["status"] == "open" and len(detail["options"]) == 3
    status, slots = send("GET", f"{GATEWAY}/api/opencity/appointments/slots", token=citizen)
    require(status, 200, slots)
    demo_location = "[DEMO] Phòng tiếp công dân OpenCity"
    demo_slot = next((item for item in slots if item["location"] == demo_location), None)
    if demo_slot is None:
        start = datetime.now(timezone.utc) + timedelta(days=2)
        sample_slot = {
            "starts_at": start.isoformat(), "ends_at": (start + timedelta(minutes=30)).isoformat(),
            "location": demo_location, "capacity": 3,
        }
        status, denied = send("POST", f"{GATEWAY}/api/opencity/appointments/slots", token=citizen,
                              body=json.dumps(sample_slot).encode(), content_type="application/json")
        require(status, 403, denied)
        status, demo_slot = send("POST", f"{GATEWAY}/api/opencity/appointments/slots",
                                 token=appointments_operator, body=json.dumps(sample_slot).encode(),
                                 content_type="application/json")
        require(status, 201, demo_slot)
    status, outsider_slots = send("GET", f"{GATEWAY}/api/opencity/appointments/slots", token=outsider)
    require(status, 200, outsider_slots)
    assert not any(item["id"] == demo_slot["id"] for item in outsider_slots)
    status, hotlines = send("GET", f"{GATEWAY}/api/opencity/hotlines", token=hotlines_operator)
    require(status, 200, hotlines)
    demo_name = "[DEMO] Hỗ trợ OpenCity"
    if not any(item["name"] == demo_name for item in hotlines):
        sample_hotline = {"name": demo_name, "unit": "Nhóm thử nghiệm OpenCity",
                          "phone": "0000000000", "area": "Môi trường thử nghiệm",
                          "hours": "Không trực", "description": "Số giả lập, không gọi.",
                          "active": True}
        status, denied = post_json(f"{GATEWAY}/api/opencity/hotlines", citizen, sample_hotline)
        require(status, 403, denied)
        status, created_hotline = post_json(f"{GATEWAY}/api/opencity/hotlines", hotlines_operator, sample_hotline)
        require(status, 201, created_hotline)
        status, hidden = send("GET", f"{GATEWAY}/api/opencity/hotlines", token=outsider)
        require(status, 200, hidden)
        assert not any(item["id"] == created_hotline["id"] for item in hidden)
    print("OpenCity smoke passed: reports, notifications, images, workflows, bulletins, surveys, appointments, hotlines, roles and tenants.")


if __name__ == "__main__":
    main()
