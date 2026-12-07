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

"""Register the HTTP routes exposed by the OpenCity backend."""

from fastapi import APIRouter

from app.api.routes import admin, administrative_feedback, air_quality, appointments, bulletins, bus_search, business_feedback, communications, community, digital_ward, facilities, hotlines, notifications, parking, reports, social_feedback, surveys, system, tourism, traffic_simulation, ward


api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(admin.router)
api_router.include_router(notifications.router)
api_router.include_router(bulletins.router)
api_router.include_router(communications.router)
api_router.include_router(community.router)
api_router.include_router(social_feedback.router)
api_router.include_router(digital_ward.router)
api_router.include_router(surveys.router)
api_router.include_router(appointments.router)
api_router.include_router(administrative_feedback.router)
api_router.include_router(business_feedback.router)
api_router.include_router(hotlines.router)
api_router.include_router(reports.router)
api_router.include_router(air_quality.router)
api_router.include_router(bus_search.router)
api_router.include_router(traffic_simulation.router)
api_router.include_router(tourism.router)
api_router.include_router(facilities.router)
api_router.include_router(parking.router)
api_router.include_router(ward.router)
