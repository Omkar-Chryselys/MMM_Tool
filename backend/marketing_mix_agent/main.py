from __future__ import annotations

import json as _json
import re
from pathlib import Path
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core.agent import agent_stream
# from config import AWS_REGION, BEDROCK_MODEL, DATA_PATH, LOGS_DIR, SAMPLE_QUERIES_PATH
from .config import AWS_REGION, BEDROCK_MODEL, DATA_PATH, LOGS_DIR, SAMPLE_QUERIES_PATH

from utils.logger import log_conversation


# ── Request / response models ─────────────────────────────────────────────────
class Message(BaseModel):
    role: str      # "user" | "assistant"
    content: str


class QueryRequest(BaseModel):
    messages: list[Message]


# ── Router ────────────────────────────────────────────────────────────────────
# Include in your app with any prefix, e.g.:
#   app.include_router(router, prefix="/mmx_agent_home")
router = APIRouter()


@router.post("/api/query")
async def query(req: QueryRequest) -> StreamingResponse:
    messages = [{"role": m.role, "content": m.content} for m in req.messages]
    user_q = next((m.content for m in reversed(req.messages) if m.role == "user"), "")

    async def _logged_stream() -> AsyncGenerator[str, None]:
        parts: list[str] = []
        async for token in agent_stream(messages):
            parts.append(token)
            yield token
        log_conversation(user_q, "".join(parts))

    return StreamingResponse(_logged_stream(), media_type="text/plain")


@router.get("/api/sample-queries")
async def sample_queries() -> dict:
    lines = [
        ln.strip()
        for ln in SAMPLE_QUERIES_PATH.read_text(encoding="utf-8").splitlines()
        if ln.strip() and ln.strip().lower() != "questions"
    ]
    return {"queries": lines}


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "model": BEDROCK_MODEL, "region": AWS_REGION, "data": str(DATA_PATH)}


# ── Log reading helpers ───────────────────────────────────────────────────────
_LOG_SEP  = "=" * 80
_LOG_DASH = "-" * 40


def _latest_log_files(stem: str) -> list[Path]:
    all_files = list(LOGS_DIR.glob(f"{stem}*"))
    base  = LOGS_DIR / stem
    dated = sorted([f for f in all_files if f.name != stem], reverse=True)
    return ([base] if base.exists() else []) + dated


def _parse_exec_entries(paths: list[Path], limit: int) -> list[dict]:
    entries: list[dict] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        blocks = [b.strip() for b in text.split(_LOG_SEP) if b.strip()]
        for block in reversed(blocks):
            ts_m = re.search(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]", block)
            if not ts_m:
                continue
            ts = ts_m.group(1)
            q_m = re.search(r"QUESTION\s*:\s*(.+)", block)
            question = q_m.group(1).strip() if q_m else ""
            if not question:
                continue
            if "GENERATED CODE:" in block:
                stdout_m = re.search(r"STDOUT:\n(.*?)(?=STDERR:)", block, re.DOTALL)
                stderr_m = re.search(r"STDERR:\n(.*?)$", block, re.DOTALL)
                stdout  = (stdout_m.group(1).strip() if stdout_m else "")[:400]
                raw_err = (stderr_m.group(1).strip() if stderr_m else "")
                entries.append({
                    "ts": ts, "question": question, "type": "custom_code",
                    "functions": [], "output": stdout,
                    "error": "" if raw_err in ("", "(none)") else raw_err[:200],
                })
            else:
                functions: list[dict] = []
                for part in block.split(_LOG_DASH):
                    fn_m = re.search(r"FUNCTION\s*(?:\d+)?\s*:\s*(.+)", part)
                    if not fn_m:
                        continue
                    args_m = re.search(r"ARGS\s*:\s*(\{.*?\})", part, re.DOTALL)
                    res_m  = re.search(r"RESULT:\n(.*?)$", part, re.DOTALL)
                    try:
                        raw_args = _json.loads(args_m.group(1)) if args_m else {}
                    except Exception:
                        raw_args = {}
                    functions.append({
                        "name": fn_m.group(1).strip(),
                        "args": {k: v for k, v in raw_args.items() if v is not None},
                        "result": (res_m.group(1).strip() if res_m else "")[:400],
                    })
                if functions:
                    entries.append({
                        "ts": ts, "question": question,
                        "type": "function_call", "functions": functions,
                    })
                else:
                    fn_any = re.search(r"FUNCTION\s*(?:\d+)?\s*:\s*(.+)", block)
                    entries.append({
                        "ts": ts, "question": question,
                        "type": fn_any.group(1).strip() if fn_any else "special",
                        "functions": [],
                    })
            if len(entries) >= limit:
                return entries
    return entries


def _parse_conv_answers(paths: list[Path]) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        for block in [b.strip() for b in text.split(_LOG_SEP) if b.strip()]:
            if "USER" not in block:
                continue
            question = answer = ""
            for part in block.split(_LOG_DASH):
                u_m = re.search(r"USER\s*:\n(.*?)$", part, re.DOTALL)
                if u_m:
                    question = u_m.group(1).strip()
                a_m = re.search(r"ASSISTANT\s*:\n(.*?)$", part, re.DOTALL)
                if a_m:
                    answer = a_m.group(1).strip()[:500]
            if question and question not in result:
                result[question] = answer.strip()
    return result


@router.get("/api/logs")
async def get_logs(limit: int = 999) -> dict:
    exec_entries = _parse_exec_entries(_latest_log_files("code_executions.log"), limit)
    answer_map   = _parse_conv_answers(_latest_log_files("conversations.log"))
    for entry in exec_entries:
        entry["answer"] = answer_map.get(entry["question"], "")
    return {"entries": exec_entries}
