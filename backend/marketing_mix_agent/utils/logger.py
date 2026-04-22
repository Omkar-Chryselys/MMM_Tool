from __future__ import annotations

import logging
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler

# from config import LOGS_DIR
from marketing_mix_agent.config import LOGS_DIR

_SEP  = "=" * 80
_LINE = "-" * 40


def make_logger(name: str, filename: str) -> logging.Logger:
    LOGS_DIR.mkdir(exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:          # avoid duplicate handlers on reload
        handler = TimedRotatingFileHandler(
            LOGS_DIR / filename,
            when="midnight",
            backupCount=30,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger


code_logger = make_logger("mmm.code", "code_executions.log")
conv_logger  = make_logger("mmm.conv",  "conversations.log")


def log_code_execution(question: str, code: str, stdout: str, stderr: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    code_logger.info(
        f"\n{_SEP}\n"
        f"[{ts}]  QUESTION : {question}\n"
        f"{_LINE}\n"
        f"GENERATED CODE:\n{code}\n"
        f"{_LINE}\n"
        f"STDOUT:\n{stdout or '(none)'}\n"
        f"STDERR:\n{stderr or '(none)'}\n"
        f"{_SEP}"
    )


def log_conversation(question: str, answer: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conv_logger.info(
        f"\n{_SEP}\n"
        f"[{ts}]\n"
        f"USER      :\n{question}\n"
        f"{_LINE}\n"
        f"ASSISTANT :\n{answer}\n"
        f"{_SEP}"
    )


def log_function_call(question: str, func_name: str, args: dict, result_str: str) -> None:
    """Log a single function call (kept for backward compatibility)."""
    log_function_calls(question, [(func_name, args, result_str)])


def log_function_calls(
    question: str,
    calls: list[tuple[str, dict, str]],
) -> None:
    """Log all function calls for one question as a single grouped entry."""
    import json
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines: list[str] = [
        f"",
        f"{_SEP}",
        f"[{ts}]  QUESTION  : {question}",
    ]
    for i, (func_name, args, result_str) in enumerate(calls, start=1):
        label = f"FUNCTION {i}" if len(calls) > 1 else "FUNCTION "
        lines.append(_LINE)
        lines.append(f"{label} : {func_name}")
        lines.append(f"ARGS      : {json.dumps(args, indent=2)}")
        lines.append(_LINE)
        lines.append(f"RESULT:")
        lines.append(result_str)
    lines.append(_SEP)
    code_logger.info("\n".join(lines))

def log_code_generation_attempt(
    question: str,
    attempt: int,
    raw_response: str,
    extracted_code: str | None,
    error: str = "",
) -> None:
    """Log raw code generation attempt with LLM response before extraction."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    code_logger.info(
        f"\n{_SEP}\n"
        f"[{ts}]  QUESTION       : {question}\n"
        f"ATTEMPT         : {attempt}\n"
        f"{_LINE}\n"
        f"LLM RAW OUTPUT:\n{raw_response}\n"
        f"{_LINE}\n"
        f"EXTRACTED CODE:\n{extracted_code or '(none)'}\n"
        f"{_LINE}\n"
        f"ERROR:\n{error or '(none)'}\n"
        f"{_SEP}"
    )