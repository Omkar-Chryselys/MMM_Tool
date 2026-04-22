from __future__ import annotations

import asyncio
import json
import threading
import time
from typing import AsyncGenerator

import boto3
from botocore.exceptions import ClientError

# from config import AWS_REGION, BEDROCK_MODEL, MAX_TOKENS
from marketing_mix_agent.config import AWS_REGION, BEDROCK_MODEL, MAX_TOKENS

# Cached client — boto3 clients are thread-safe; reuse across calls.
_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)

_THROTTLE_CODES = {"ThrottlingException", "ServiceUnavailableException", "RequestLimitExceeded"}
_MAX_RETRIES = 3


def _to_bedrock_messages(messages: list[dict]) -> tuple[str | None, list[dict]]:
    """Split a messages list into (system_prompt, user/assistant turns)."""
    system: str | None = None
    turns: list[dict] = []
    for m in messages:
        if m["role"] == "system":
            system = m["content"]
        else:
            turns.append({"role": m["role"], "content": m["content"]})
    return system, turns


async def bedrock_complete(messages: list[dict]) -> str:
    """Non-streaming single completion via Bedrock (used for dispatch phase)."""
    system, turns = _to_bedrock_messages(messages)
    body: dict = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": MAX_TOKENS,
        "temperature": 0.1,   # deterministic for dispatch
        "messages": turns,
    }
    if system:
        body["system"] = system

    def _invoke() -> str:
        for attempt in range(_MAX_RETRIES):
            try:
                resp = _client.invoke_model(
                    modelId=BEDROCK_MODEL,
                    body=json.dumps(body),
                    contentType="application/json",
                    accept="application/json",
                )
                return json.loads(resp["body"].read())["content"][0]["text"]
            except ClientError as exc:
                code = exc.response["Error"]["Code"]
                if code in _THROTTLE_CODES and attempt < _MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)  # exponential backoff: 1s, 2s
                    continue
                raise
        raise RuntimeError("Bedrock invoke_model failed after retries")

    return await asyncio.to_thread(_invoke)


async def bedrock_stream(messages: list[dict]) -> AsyncGenerator[str, None]:
    """Streaming completion via Bedrock (used for the final interpreted answer)."""
    system, turns = _to_bedrock_messages(messages)
    body: dict = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": MAX_TOKENS,
        "messages": turns,
    }
    if system:
        body["system"] = system

    queue: asyncio.Queue[str | None] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _run() -> None:
        for attempt in range(_MAX_RETRIES):
            try:
                resp = _client.invoke_model_with_response_stream(
                    modelId=BEDROCK_MODEL,
                    body=json.dumps(body),
                    contentType="application/json",
                    accept="application/json",
                )
                for event in resp["body"]:
                    chunk = event.get("chunk")
                    if chunk:
                        data = json.loads(chunk["bytes"])
                        if data.get("type") == "content_block_delta":
                            text = data.get("delta", {}).get("text", "")
                            if text:
                                loop.call_soon_threadsafe(queue.put_nowait, text)
                break  # success — exit retry loop
            except ClientError as exc:
                code = exc.response["Error"]["Code"]
                if code in _THROTTLE_CODES and attempt < _MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                msg = f"\n\n**Bedrock error:** {exc.response['Error']['Message']}"
                loop.call_soon_threadsafe(queue.put_nowait, msg)
                break
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, f"\n\n**Error:** {exc}")
                break
        loop.call_soon_threadsafe(queue.put_nowait, None)

    threading.Thread(target=_run, daemon=True).start()

    while True:
        token = await queue.get()
        if token is None:
            break
        yield token
