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

"""Shared OpenCity configuration."""

import os

INTERNAL_SECRET = os.getenv("INTERNAL_GATEWAY_SECRET", "")
DATA_URL = os.getenv("DATA_URL", "http://data:8000")
WORKFLOW_URL = os.getenv("WORKFLOW_URL", "http://workflow:8000")
AI_URL = os.getenv("AI_URL", "http://opencity-ai:8000")
VLM_URL = os.getenv("VLM_URL", "").rstrip("/")
VLM_MODEL_REVISION = os.getenv("VLM_MODEL_REVISION", "52d6c8ffea26cc873ac5ad116f8631268d7eb503")
VLM_REQUEST_TIMEOUT = int(os.getenv("VLM_REQUEST_TIMEOUT", "35"))
VLM_JOB_TIMEOUT = 2 * VLM_REQUEST_TIMEOUT + 20
MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
REPORT_CATEGORIES = {"Hạ tầng", "Môi trường", "Giao thông", "Chiếu sáng", "Cây xanh", "Khác"}
REPORT_UNITS = {
    "Hạ tầng": "infrastructure", "Chiếu sáng": "infrastructure",
    "Môi trường": "environment", "Cây xanh": "environment",
    "Giao thông": "transport", "Khác": "intake",
}
MANAGEMENT_ROLES = {
    "reports": "reports_operator",
    "administrative_feedback": "administrative_feedback_operator",
    "business_feedback": "business_feedback_operator",
    "bulletins": "bulletins_operator",
    "surveys": "surveys_operator",
    "appointments": "appointments_operator",
    "air_quality": "air_quality_operator",
    "hotlines": "hotlines_operator",
    "communications": "communications_operator",
    "community_groups": "community_groups_operator",
    "social_feedback": "social_feedback_operator",
    "digital_ward": "digital_ward_operator",
    "bus_search": "bus_search_operator",
    "tourism": "tourism_operator",
    "facilities": "facilities_operator",
}
NEWS_DB_PATH = os.getenv("NEWS_DB_PATH", "data/bulletins.sqlite3")
SURVEY_DB_PATH = os.getenv("SURVEY_DB_PATH", "data/surveys.sqlite3")
REPORT_DB_PATH = os.getenv("REPORT_DB_PATH", "data/report-routing.sqlite3")
APPOINTMENT_DB_PATH = os.getenv("APPOINTMENT_DB_PATH", "data/appointments.sqlite3")
ADMIN_FEEDBACK_DB_PATH = os.getenv("ADMIN_FEEDBACK_DB_PATH", "data/administrative-feedback.sqlite3")
AIR_QUALITY_DB_PATH = os.getenv("AIR_QUALITY_DB_PATH", "data/air-quality.sqlite3")
WAQI_API_TOKEN = os.getenv("WAQI_API_TOKEN", "")
BUS_SEARCH_DB_PATH = os.getenv("BUS_SEARCH_DB_PATH", "data/bus-search.sqlite3")
TRAFFIC_SIMULATION_DB_PATH = os.getenv(
    "TRAFFIC_SIMULATION_DB_PATH", "data/traffic-simulation.sqlite3"
)
OSM_OVERPASS_URL = os.getenv("OSM_OVERPASS_URL", "https://overpass-api.de/api/interpreter")
BUSINESS_FEEDBACK_DB_PATH = os.getenv("BUSINESS_FEEDBACK_DB_PATH", "data/business-feedback.sqlite3")
HOTLINES_DB_PATH = os.getenv("HOTLINES_DB_PATH", "data/hotlines.sqlite3")
COMMUNITY_DB_PATH = os.getenv("COMMUNITY_DB_PATH", "data/community.sqlite3")
SOCIAL_FEEDBACK_DB_PATH = os.getenv("SOCIAL_FEEDBACK_DB_PATH", "data/social-feedback.sqlite3")
DIGITAL_WARD_DB_PATH = os.getenv("DIGITAL_WARD_DB_PATH", "data/digital-ward.sqlite3")
TOURISM_DB_PATH = os.getenv("TOURISM_DB_PATH", "data/tourism.sqlite3")
TOURISM_SEED_PATH = os.getenv("TOURISM_SEED_PATH", "data/tourism_osm.geojson")
FACILITIES_DB_PATH = os.getenv("FACILITIES_DB_PATH", "data/facilities.sqlite3")
VALID_UNITS = frozenset(REPORT_UNITS.values())
AUTO_TRIAGE = os.getenv("AUTO_TRIAGE", "true").lower() in ("true", "1", "yes")

