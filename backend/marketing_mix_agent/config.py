from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()                    # production: finds .env from CWD upward
load_dotenv(Path(__file__).parent / ".env")  # dev fallback: package-local .env

AWS_REGION          = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL       = os.getenv("BEDROCK_MODEL", "us.anthropic.claude-3-5-sonnet-20241022-v2:0")

_BASE               = Path(__file__).parent
DATA_PATH           = _BASE / "knowledge_bases/Data/ModelData.csv"
SCHEMA_CONFIG_PATH  = _BASE / "knowledge_bases/Data/schema_config.json"
INSTRUCTION_PATH    = _BASE / "knowledge_bases/prompts/instruction.txt"
SAMPLE_QUERIES_PATH = _BASE / "sample_queries.txt"

MAX_OUTPUT_CHARS    = 4000   # truncate code output sent to interpreter
CODE_EXEC_TIMEOUT   = 30     # seconds for subprocess
MAX_TOKENS          = int(os.getenv("MAX_TOKENS", "4096"))

LOGS_DIR            = _BASE / "logs"
