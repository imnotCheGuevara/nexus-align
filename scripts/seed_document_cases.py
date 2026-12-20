"""Idempotently preload the four source-backed cases without any model calls."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.case_catalog import CaseCatalog

if __name__ == '__main__':
    catalog = CaseCatalog(Path(os.getenv('NEXUS_STORE', '.nexus-runs')))
    for case in catalog.listing():
        print(f"{case['case_id']} {case['version']}: {len(case['sources'])} documents")
