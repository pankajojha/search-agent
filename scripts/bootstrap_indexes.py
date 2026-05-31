#!/usr/bin/env python3
"""One-time bootstrap: create indexes and run initial data ingestion.

Usage:
  python scripts/bootstrap_indexes.py [--delete-existing]
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.indexing.index_manager import create_all_indexes
from services.ingestion.scheduler import run_full_ingestion
import structlog

log = structlog.get_logger()


async def main(delete_existing: bool = False) -> None:
    log.info("bootstrap_start", delete_existing=delete_existing)

    log.info("creating_indexes")
    create_all_indexes(delete_existing=delete_existing)

    log.info("starting_ingestion")
    results = await run_full_ingestion()
    log.info("bootstrap_complete", results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete-existing", action="store_true", help="Drop and recreate indexes")
    args = parser.parse_args()
    asyncio.run(main(args.delete_existing))
