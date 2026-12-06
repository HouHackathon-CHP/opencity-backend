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

"""Citizen and operator endpoints for administrative-procedure feedback."""

from fastapi import APIRouter, Depends

from app.core.security import Caller, caller
from app.schemas.administrative_feedback import FeedbackInput, FeedbackNote
from app.services import administrative_feedback as service


router = APIRouter()


@router.get("/administrative-feedback")
def list_feedback(identity: Caller = Depends(caller)) -> list[dict]:
    return service.list_feedback(identity)


@router.post("/administrative-feedback", status_code=201)
def create_feedback(body: FeedbackInput, identity: Caller = Depends(caller)) -> dict:
    return service.create_feedback(body, identity)


@router.get("/administrative-feedback/{feedback_id}")
def get_feedback(feedback_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.get_feedback(feedback_id, identity)


@router.post("/administrative-feedback/{feedback_id}/review")
def start_review(feedback_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.transition(feedback_id, identity, "start_review")


@router.post("/administrative-feedback/{feedback_id}/answer")
def answer(feedback_id: str, body: FeedbackNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(feedback_id, identity, "answer", body.note)


@router.post("/administrative-feedback/{feedback_id}/clarification")
def ask_clarification(feedback_id: str, body: FeedbackNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(feedback_id, identity, "clarification", body.note)


@router.post("/administrative-feedback/{feedback_id}/close")
def close_feedback(feedback_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.transition(feedback_id, identity, "close")
