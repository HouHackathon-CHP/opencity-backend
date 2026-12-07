# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0
"""Shared access to the local Qwen model."""

import asyncio
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.core import config


MODEL_ALIAS = "opencity-qwen3-vl"
INFERENCE_SLOT = asyncio.Lock()
Result = TypeVar("Result", bound=BaseModel)


async def structured(client: httpx.AsyncClient, schema_type: type[Result], messages: list[dict]) -> Result:
    response = await client.post(f"{config.VLM_URL}/v1/chat/completions", json={
        "model": MODEL_ALIAS,
        "temperature": 0,
        "max_tokens": 160,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": schema_type.__name__, "strict": True, "schema": schema_type.model_json_schema(),
        }},
        "messages": messages,
    })
    response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete model response")
    return schema_type.model_validate_json(choice["message"]["content"])
