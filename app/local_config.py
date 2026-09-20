"""Read optional, untracked backend settings without evaluating shell code."""
import os
from pathlib import Path


def load_local_config():
    path = Path(__file__).resolve().parents[1] / '.env.local'
    if not path.is_file():
        return
    allowed = {'DEEPSEEK_API_KEY', 'NEXUS_HTTP_TRANSPORT', 'NEXUS_BUDGET_CNY', 'NEXUS_MAX_MODEL_CALLS'}
    for line in path.read_text().splitlines():
        key, separator, value = line.partition('=')
        if separator and key.strip() in allowed:
            os.environ.setdefault(key.strip(), value.strip().strip('\"\''))
