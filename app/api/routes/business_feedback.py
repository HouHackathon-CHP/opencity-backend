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

"""Business petition API."""

from fastapi import APIRouter, Depends

from app.core.security import Caller, caller
from app.schemas.business_feedback import PetitionInput, PetitionNote
from app.services import business_feedback as service


router = APIRouter()


@router.get("/business-feedback")
def list_petitions(identity: Caller = Depends(caller)) -> list[dict]:
    return service.list_petitions(identity)


@router.post("/business-feedback", status_code=201)
def create_petition(body: PetitionInput, identity: Caller = Depends(caller)) -> dict:
    return service.create_petition(body, identity)


@router.get("/business-feedback/{petition_id}")
def get_petition(petition_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.get_petition(petition_id, identity)


@router.post("/business-feedback/{petition_id}/review")
def review(petition_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "review")


@router.post("/business-feedback/{petition_id}/request-info")
def request_info(petition_id: str, body: PetitionNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "request_info", body.note)


@router.post("/business-feedback/{petition_id}/provide-info")
def provide_info(petition_id: str, body: PetitionNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "provide_info", body.note)


@router.post("/business-feedback/{petition_id}/resolve")
def resolve(petition_id: str, body: PetitionNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "resolve", body.note)


@router.post("/business-feedback/{petition_id}/reopen")
def reopen(petition_id: str, body: PetitionNote, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "reopen", body.note)


@router.post("/business-feedback/{petition_id}/close")
def close(petition_id: str, identity: Caller = Depends(caller)) -> dict:
    return service.transition(petition_id, identity, "close")
