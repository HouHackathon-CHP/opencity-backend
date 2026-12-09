<!-- SPDX-FileCopyrightText: 2026 HouHackathon-CHP
     SPDX-License-Identifier: Apache-2.0 -->

# OpenCity Backend — domain API

Business API for the [OpenCity frontend](https://github.com/HouHackathon-CHP/opencity-frontend) and [citizen mobile app](https://github.com/HouHackathon-CHP/opencity-mobile), deployed **behind** the [DX-OS Core](https://github.com/HouHackathon-CHP/dxos-core) gateway. Each application component lives in its own repository. The core remains headless and reusable.

## Responsibilities

The API follows a layered FastAPI layout: `app/main.py` creates the application;
`app/api/routes` exposes HTTP endpoints; `app/schemas` validates requests;
`app/services` holds reusable business rules; `app/repositories` owns local
persistence helpers; and `app/core` contains configuration, gateway identity and
DX-OS integration. See
[`docs/architecture.md`](docs/architecture.md) for the directory contract.

See the [AI training data guide](docs/ai-training-data.md) for dispatcher labels, report revisions, and evaluation splits.

- Validate field report data and image size/type.
- Compose a tenant-scoped data record, optional stored object, and `report-handling` workflow instance.
- Return one domain response to the frontend instead of exposing the data/workflow APIs as its application contract.
- Dispatch reports across units with deadlines, acceptance, progress notes, transfer requests and an audit trail. Enforce tenant, owner and assigned-unit access on every report and attachment request.
- Store report notifications for citizens, assigned units and dispatchers, with per-user read state and idempotent deadline reminders.
- Publish tenant-scoped news and alerts for citizen apps. Only `bulletins_operator` or `admin` can publish; all authenticated members of that tenant can read.
- Run tenant-scoped, single-choice surveys. `surveys_operator` or `admin` can publish and close them; each account can answer once.
- Manage local citizen reception appointments: `appointments_operator` publishes future slots and confirms or rejects requests; citizens request and cancel their own appointments. Confirmations respect per-slot capacity.
- Receive administrative-procedure feedback in a separate module: citizens submit and follow their own cases; `administrative_feedback_operator` reviews and answers cases in its tenant; citizens may ask for clarification or close an answered case. Every transition is recorded.
- Receive business petitions with a self-declared company name, tax code and representative. `business_feedback_operator` may review, request information and answer petitions in its tenant; the submitter may provide information, request another review or close the case. The prototype does not verify tax codes against an official registry.
- Summarize visible reports for the staff SLA dashboard: state counts, unassigned cases, next-24-hour deadlines, overdue cases, unit workload and a priority queue. The API applies the same report visibility rules before aggregating.
- Offer dispatcher-only, human-reviewed text triage: suggest a unit and attention level, surface similar reports, and record whether the final unit matched the suggestion. It does not auto-dispatch or interpret images.
- Give `admin` an operational overview with tenant-scoped totals for reports, appointments, feedback, bulletins, surveys and hotlines. Account and role management remains in Keycloak.
- Maintain a tenant-scoped hotline directory: `hotlines_operator` or `admin` can publish, edit and hide contact entries; citizens see only active entries. Tapping a number in the Android app opens the phone dialer.

## Local stack

### Register OpenCity as a connected application

After upgrading Core, obtain a tenant administrator's Keycloak access token and set
`DXOS_TOKEN` in your terminal. In this repository run:

```powershell
python scripts/register_connection.py --gateway http://localhost:8000
docker compose up -d --no-build --no-deps opencity-backend opencity-ai
```

The script installs `integration/manifest.json`, creates a scoped backend credential,
and writes `OPENCITY_GATEWAY_SECRET` and `DXOS_CONNECTION_TOKEN` into the ignored local
`.env`, preserving existing settings. Compose uses those values on the next recreate.
Use `--rotate` to replace and revoke the locally saved connection credential. Keep a
protected backup of `.env`: the inbound application secret is only returned on first
installation. Build the updated backend/Core images before switching an existing stack.

The backend then calls Data/Workflow through the gateway with its scoped credential,
and no longer receives Core's internal shared secret. Core restricts it to `field-report`
records, `report-handling` workflows and the explicit scopes in its manifest. The
`identity.delegate` scope trusts this backend to represent its users; tenant is fixed
by the credential and delegated roles are capped to `citizen` and `operator`.
The admin console at `/admin/connections` can upgrade, disable, re-enable or revoke
credentials. This platform administration page calls Core directly, so it remains
usable when the OpenCity business API has been disabled.

Keep `dxos-core`, `opencity-backend`, `opencity-ai`, and `opencity-frontend` as sibling directories. From `opencity-backend`, start the complete web demo with Docker and Compose 2.20 or newer.

```sh
docker compose up
```

Open [OpenCity](http://localhost:3000) and use citizen self-registration. Compose builds and serves the web frontend, and starts Keycloak, gateway, data, workflow, OpenCity API and CPU AI. The first build needs network access for images, packages and the pinned E5 and PhoWhisper Tiny models. Pass `-d` to run in the background.

The demo publishes only on loopback. `compose.demo.env` supplies public local defaults. An ignored `.env` in `opencity-backend` can override those values. Use private secrets and deployment-specific identity and proxy settings for a shared installation.

For the complete AI stack on a Linux server, run `bash scripts/start.sh -d`. It selects the second visible NVIDIA GPU when at least two are present, the first when one is present, and CPU when no NVIDIA GPU is visible. The script then runs `docker compose up` with the selected configuration. [Hardware requirements and photo check setup](docs/photo-check.md).

The backend is internal. The browser uses `http://localhost:8000/api/opencity/...` and the gateway injects identity headers. Private routes require a valid Keycloak access token. The [Android app](https://github.com/HouHackathon-CHP/opencity-mobile) has its own build instructions.

To provision optional staff demo accounts and fixtures, create `dxos-core/.env` from its example and set local secrets. Use the same `KEYCLOAK_ADMIN_PASSWORD` in both projects' local `.env` files, then run `python ../dxos-core/scripts/smoke.py` and `python scripts/smoke_app.py`. For a varied report map and SLA dashboard, run `python scripts/seed_dashboard_demo.py`. All three scripts can be rerun.

The local Compose stack also permits anonymous GET requests for published bulletins, active hotlines, visible air-quality stations, bus lookup, and the SUMO traffic replay through the gateway. These requests use the configured public tenant `demo`; logged-in users retain their own tenant scope. POST/PUT/PATCH/DELETE, private routes, hidden air-quality stations, and the generic core APIs still require a token. Change the public tenant and review the route allowlist in `compose.stack.yaml` before deploying another tenant.

To load live air-quality readings from WAQI, set `WAQI_API_TOKEN` in the ignored `opencity-backend/.env` and run `docker compose up -d` again. The public tenant automatically refreshes WAQI map points within the Hanoi bounds on first access and every 15 minutes. Points without a current AQI remain visible with an empty reading. Operators can run `/air-quality/sync` to force a refresh. A token previously saved through the operator UI takes precedence over the environment value.

## SUMO traffic replay

The traffic screen replays the team's own SUMO simulation output. It is explicitly labeled as simulated data and is not a live traffic feed. The source JSON files stay outside Git because they are about 180 MB; the compose stack mounts `../datasets/greenmap-traffic-sumo` read-only and stores the imported index in the existing persistent backend data volume.

After starting the stack, import the two `simulation_data_part*.json` files once:

```powershell
docker compose exec opencity-backend python -m scripts.import_traffic_simulation --source-dir /traffic-simulation-source
```

If the source folder is somewhere else, set `TRAFFIC_SIMULATION_SOURCE_DIR` in `opencity-backend/.env` to its absolute path, then recreate the backend container before importing. The read-only endpoints are `GET /api/opencity/traffic-simulation/summary`, `GET /api/opencity/traffic-simulation/segments`, and `GET /api/opencity/traffic-simulation/frame?time_sec=0`. `segments` returns static GeoJSON LineStrings reconstructed from each SUMO lane's unique coordinate samples; `frame` returns per-lane speed and congestion values so clients can recolor cached lines without downloading geometry at every timestep.

The backend image includes `data/bus_osm.geojson`, a static OpenStreetMap snapshot dated 2026-11-11. The service imports it into the persistent volume on first bus lookup with an empty database. See the [data notices](data/README.md) for the other snapshots, attribution and license information.

Run `python scripts/provision_roles.py` after the core smoke script to create or update the local demo staff and OpenCity portal admin accounts. Every account has a `DEMO_<ROLE>_USERNAME` / `DEMO_<ROLE>_PASSWORD` pair in `dxos-core/.env`; the full list is in the core's `.env.example`. Existing local `.env` files without the new staff keys still fall back to `DEMO_OPERATOR_PASSWORD`, but add separate passwords before sharing the stack. `DEMO_ADMIN_*` is the OpenCity portal admin, separate from the Keycloak master admin. This script is idempotent and also runs at the start of `scripts/smoke_app.py`. For real staff, assign the `reports_dispatcher` role to intake coordinators, or the `reports_operator` role and an admin-managed `unit_id` attribute to unit handlers. Supported units are `infrastructure`, `environment`, `transport`, and `intake`. Other feature roles need no unit attribute. `admin` grants all management features and all report units. The core's legacy `operator` role grants no OpenCity management permission.

`GET /me/capabilities` returns management features, report unit and dispatcher capability. Citizens see their own reports; dispatchers see all reports in their tenant; unit handlers see only reports explicitly assigned to their unit. The category suggests an initial unit (`Hạ tầng`/`Chiếu sáng` → `infrastructure`; `Môi trường`/`Cây xanh` → `environment`; `Giao thông` → `transport`; `Khác` → `intake`), but does not grant that unit access. Existing reports without a saved assignment appear in the dispatcher inbox until dispatched. The backend checks unit scope again on details, attachments, workflow retry and actions. The web hides unauthorized routes, while API checks remain authoritative.

The coordinator dispatches with `unit_id`, a timezone-aware future `due_at`, and a note. This advances the core workflow to `assigned` and saves the routing decision in `report-routing.sqlite3` on the local persistent volume. The unit accepts, posts progress notes and resolves, or requests transfer to another unit. The coordinator reassigns or rejects the request. Reassignment revokes the old unit's access. Notes and routing events are included in the citizen-visible history, so staff must write public-facing text. The web report inbox can filter overdue cases. SQLite is for the local single-instance prototype; a multi-replica deployment needs a shared transactional database.

`GET /notifications` returns the 100 latest in-app notices visible to the caller. New reports notify dispatchers; dispatch and workflow updates notify the citizen and relevant staff. Unit notices stop being visible when a report moves away from that unit. `POST /notifications/{id}/read` marks a notice read for the current account only. Listing also creates deduplicated reminders for cases due within 24 hours or already overdue. This is an in-app inbox, not an OS push service or a background scheduler; reminders are materialized when a signed-in client polls the API.

The newer local feature roles are `hotlines_operator`, `communications_operator`,
`community_groups_operator`, `social_feedback_operator`, and `digital_ward_operator`.
Run `python scripts/provision_roles.py` after updating the backend to create their demo accounts.
Each feature has a separate tenant-scoped API and web management page. The Android app is citizen-facing.
Community posts are visible to joined members and community operators. Consultation opinions
are private to their author and the consultation operator. Digital ward profiles must be
entered by an operator; no official ward directory or contact details are bundled.
After the local stack starts and roles are provisioned, run
`.venv\Scripts\python scripts\smoke_new_features.py` to verify the five new APIs
through Keycloak and the DX-OS gateway. It reuses clearly marked demo records.

### Routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/me/capabilities` | List the caller's management features |
| `GET` | `/admin/overview` | Admin-only tenant operations summary |
| `GET`, `POST` | `/hotlines` | List visible contacts or add one as hotline operator |
| `PUT` | `/hotlines/{id}` | Update or hide a contact as hotline operator |
| `GET` | `/notifications` | List visible in-app notices and materialize deadline reminders |
| `POST` | `/notifications/{id}/read` | Mark a visible notice read for this account |
| `GET` | `/reports` | List reports visible to the caller |
| `GET` | `/reports/dashboard` | Staff-only scoped SLA summary and priority queue |
| `GET` | `/reports/triage-metrics` | Dispatcher-only suggestion and review counts |
| `POST` | `/reports` | Create a report (multipart form, optional photo) |
| `GET` | `/reports/{id}` | Report and workflow history |
| `GET`, `POST` | `/reports/{id}/triage-suggestion` | Read or generate a dispatcher-only suggestion |
| `POST` | `/reports/{id}/dispatch` | Coordinator assigns/reassigns unit and deadline |
| `POST` | `/reports/{id}/accept` | Assigned unit accepts work |
| `POST` | `/reports/{id}/progress` | Accepted unit posts a public progress note |
| `POST` | `/reports/{id}/transfer-request` | Assigned unit requests another unit |
| `POST` | `/reports/{id}/transfer-request/reject` | Coordinator rejects transfer with a reason |
| `POST` | `/reports/{id}/actions/resolve` | Accepted unit completes the report |
| `POST` | `/reports/{id}/retry-workflow` | Recover a saved record without a workflow |
| `GET` | `/reports/{id}/attachments/{object_id}` | Download a report's permitted image |
| `GET` | `/bulletins`, `/bulletins/{id}` | Read tenant-scoped news and alerts |
| `POST` | `/bulletins` | Publish a news item or alert (`bulletins_operator`) |
| `GET` | `/surveys`, `/surveys/{id}` | Read tenant surveys and permitted results |
| `POST` | `/surveys` | Publish a survey with 2–8 options (`surveys_operator`) |
| `POST` | `/surveys/{id}/answers` | Answer once with an option ID |
| `POST` | `/surveys/{id}/close` | Close a survey (`surveys_operator`) |
| `GET`, `POST` | `/appointments/slots` | Browse or publish future citizen reception slots |
| `GET`, `POST` | `/appointments` | List visible requests or submit one |
| `GET`, `POST` | `/administrative-feedback` | List visible procedure feedback or submit one |
| `GET` | `/administrative-feedback/{id}` | Read an owned or operator-visible case with history |
| `POST` | `/administrative-feedback/{id}/review` | Operator starts review |
| `POST` | `/administrative-feedback/{id}/answer` | Operator posts a public answer |
| `POST` | `/administrative-feedback/{id}/clarification` | Citizen asks for clarification |
| `POST` | `/administrative-feedback/{id}/close` | Citizen closes an answered case |
| `GET`, `POST` | `/business-feedback` | List visible petitions or submit one |
| `GET` | `/business-feedback/{id}` | Read an owned or operator-visible petition |
| `POST` | `/business-feedback/{id}/review` | Operator starts review |
| `POST` | `/business-feedback/{id}/request-info` | Operator requests more information |
| `POST` | `/business-feedback/{id}/provide-info` | Submitter provides information |
| `POST` | `/business-feedback/{id}/resolve` | Operator answers the petition |
| `POST` | `/business-feedback/{id}/reopen` | Submitter requests another review |
| `POST` | `/business-feedback/{id}/close` | Submitter closes a resolved petition |
| `POST` | `/appointments/{id}/decision` | Confirm or reject (`appointments_operator`) |
| `POST` | `/appointments/{id}/cancel` | Cancel one's own pending or confirmed request |

The gateway prefixes these with `/api/opencity`.

The triage service calls the separate internal [OpenCity AI](https://github.com/HouHackathon-CHP/opencity-ai) service with report text, location and time, curated examples, prior assignments and similar-case candidates from the same tenant. Results and a final unit review are saved in the report-routing SQLite database. The dispatcher can change the suggested unit and must set a deadline. When text provides no matching signal, the suggestion falls back to general intake and normal attention for manual review. The attention level is advisory and does not alter SLA rules. Text scores are relative rankings, not calibrated confidence; image contents are not analyzed. The backend sends only reports visible to the dispatcher; the AI service is internal to Compose and requires the shared service secret.

`seed_dashboard_demo.py` inserts five `[DEMO SLA]` reports at different Hanoi coordinates, dispatches four of them with different future deadlines, and leaves one awaiting dispatch. It is idempotent. The short deadlines become overdue naturally if the stack remains running; the script never rewrites existing deadlines.

Bulletins use a separate persistent SQLite volume in the local Compose stack. They are entered by an operator; no official news feed is bundled. `POST /bulletins` accepts `category` (`news` or `alert`), `title`, `summary`, `body`, and optional `area`, `latitude`, `longitude`. The smoke script inserts one clearly marked `[DEMO]` alert if it is absent, so the mobile map and feed can be tested.

Surveys use a separate SQLite file in that persistent volume. The API enforces one answer per user and validates that the chosen option belongs to the survey. Citizens see vote totals only after they answer or the survey closes; operators see totals while it is open. `smoke_app.py` seeds one `[DEMO]` survey without submitting an answer for the citizen account.

Citizen reception appointments use `appointments.sqlite3` in the same persistent volume. `smoke_app.py` opens a clearly marked `[DEMO]` slot for local testing. These appointments exist only in OpenCity; they are not reservations in an official government service. The separate "Đặt lịch thực hiện DVC" catalog connector stays unavailable until a provider integration exists.

## Development

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python scripts\check_direct_licenses.py
.venv\Scripts\python -m pytest -q
```

This is a prototype API. The core provides ClamAV scanning before storage and the backend preflights report photos before record creation. Production still needs rate limiting, migration, scheduled backups and secret management. A record is intentionally retained if photo upload or workflow startup fails; the response contains warnings and the workflow can be retried. The backend does not connect to any official government service.

## License

Apache-2.0. [LICENSE](LICENSE) contains the full text. The five direct Python packages are pinned and checked against reviewed OSI-approved licenses. See the [license audit](docs/license-audit.md) for model weights, datasets and external service terms.

## BPMN and application integration

New report workflows run on Flowable through the existing core API. Assignment passes `due_at`; reassignment updates the timer. Escalation keeps the core state `assigned` and adds `sla_escalated`; report responses include `workflow_engine`. Legacy JSON instances remain supported. Scanner failures (503) and detections (422) reject photo preflight before report creation; later failures are not an atomic rollback of the complete operation.

The core also supports declarative applications through `/api/apps`, separate from `/api/opencity`. This backend remains a coded domain application; it is not necessary to convert maps, traffic simulation or specialized logic into manifests. See [architecture](docs/architecture.md) and the [integration guide](https://houhackathon-chp.github.io/opencity-documents/architecture/application-integration/).

## AQI → hồ sơ môi trường → kiểm chứng

Nghiệp vụ `opencity-environment` trong `integration/packages/` là gói biểu mẫu và
BPMN thực chạy trên Core. Backend chỉ đọc số đo AQI đã lưu, chụp dữ liệu nguồn,
gọi năng lực phân loại dùng chung `/api/intelligence/classify` và tạo hồ sơ.
Core thực thi quy trình, quyền và lịch sử; giao diện `/apps` tự dựng theo gói.

Sau khi cập nhật cả Core, AI, backend và frontend trên `dev`, đăng nhập admin để
lấy `DXOS_TOKEN`, rồi chạy từ repo backend:

```powershell
python scripts/register_connection.py --rotate
python ../dxos-core/scripts/packages.py install integration/packages/opencity-environment
docker compose up --build -d
```

Nếu đã đăng ký ứng dụng, giữ `.env` chứa secret cũ; không xóa để tạo lại credential.
`--rotate` bổ sung scope mới của manifest 1.1.0 và thu hồi credential cũ. Có thể cài
gói bằng giao diện `/apps` của admin, tải cả ba JSON và `response.bpmn`.

1. Tài khoản `air_quality_operator` mở `/air-quality`, chọn trạm hoạt động có số đo,
   điền ghi chú và chọn **Tạo hồ sơ từ số đo này**. Không tạo khi trạm thiếu dữ liệu.
2. Chọn mở hồ sơ. Số đo, reading ID, thời gian, bản chụp nguồn và AI request ID
   được lưu trong sự kiện tạo. Cùng người dùng/cùng số đo bấm lại trả cùng hồ sơ
   với payload đầu tiên; sửa ghi chú trong hồ sơ nếu cần.
3. Một cán bộ khác có `air_quality_operator` hoặc admin duyệt/từ chối. Người tạo
   không tự duyệt. AI không tự chuyển trạng thái hay phát cảnh báo cho người dân.
4. Cán bộ thực hiện, cập nhật kết quả và chọn `finish`; người khác kiểm tra và
   đóng hồ sơ. Quá hạn 48 giờ chuyển cho admin. Nếu AI lỗi, hồ sơ ghi
   `unavailable` và vẫn chờ người duyệt, không giả kết quả suy luận.
5. Admin vào `/admin/data`, tạo bản chụp, chọn nhóm `business-case` để truy sự kiện
   nguồn và nhóm `inference` để xem lần phân loại tương ứng qua `ai_request_id`.

AI dùng E5 với nhãn/ví dụ tham chiếu do ứng dụng cung cấp. Điểm xếp hạng không
phải xác suất đã hiệu chuẩn; gợi ý có thể từ chối kết luận. Gói chưa tự động tạo
hồ sơ từ luồng MQTT và không chứng minh độ chính xác của cảm biến/WAQI. Bản chụp
giữ dữ liệu đã nhận; trường nguồn chỉnh sửa sau đó vẫn truy được bản gốc qua audit.

CI chạy gói thật với Keycloak, Flowable, PostgreSQL, Parquet và DuckDB trong stack
riêng. Dữ liệu nguồn/AI của bài CI là fixture ghi rõ, kiểm thử AI thật chạy ở repo AI.
