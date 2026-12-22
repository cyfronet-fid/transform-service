"""Harvest Most Wiedzy open research data and index it in Solr."""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import pandas as pd
import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from eosc_pl.transform.schemas.most_wiedzy.output.dataset import dataset_output_schema
from eosc_pl.transform.transformers.pd.most_wiedzy.dataset import DatasetTransformer

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
logger = logging.getLogger(__name__)
API_URL = "https://api.mostwiedzy.pl/v1/aggregator/openResearchData"


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def build_session() -> requests.Session:
    """Create a session with bounded retries for transient HTTP failures."""
    retry = Retry(
        total=4,
        connect=4,
        read=2,
        status=4,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET", "POST"}),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    return session


def fetch_data(
    offset: int = 0, size: int = 100, *, session: requests.Session | None = None
) -> list[dict[str, Any]]:
    """Fetch one validated page from the Most Wiedzy API."""
    token = os.getenv("MOST_WIEDZY_API_TOKEN")
    if not token:
        raise RuntimeError("Set MOST_WIEDZY_API_TOKEN in eosc_pl/.env")
    if offset < 0 or size <= 0:
        raise ValueError("offset must be non-negative and size must be positive")
    response = (session or requests).get(
        os.getenv("MOST_WIEDZY_API_URL", API_URL),
        headers={"Authorization": token},
        params={"from": offset, "size": size},
        timeout=int(os.getenv("MOST_WIEDZY_TIMEOUT", "60")),
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
        raise ValueError("Most Wiedzy API response must be a list of objects")
    return data


def transform_data(data: list[dict[str, Any]]) -> pd.DataFrame:
    """Transform API records and retain fields accepted by the Solr schema."""
    if not data:
        return pd.DataFrame(columns=list(dataset_output_schema))
    transformed = DatasetTransformer()(pd.DataFrame(data))
    columns = [
        column for column in dataset_output_schema if column in transformed.columns
    ]
    return transformed.loc[:, columns]


def iter_transformed_batches(
    *,
    batch_size: int = 100,
    limit: int | None = None,
    session: requests.Session | None = None,
) -> Iterator[list[dict[str, Any]]]:
    """Yield transformed pages until the API is exhausted or limit is reached."""
    if batch_size <= 0 or (limit is not None and limit <= 0):
        raise ValueError("batch_size and limit must be positive")
    offset = 0
    while limit is None or offset < limit:
        size = min(batch_size, limit - offset) if limit is not None else batch_size
        raw = fetch_data(offset, size, session=session)
        if not raw:
            break
        frame = transform_data(raw)
        records = (
            frame.astype(object).where(pd.notna(frame), None).to_dict(orient="records")
        )
        if records:
            yield records
        offset += len(raw)
        logger.info("Processed %d Most Wiedzy records", offset)
        if len(raw) < size:
            break


def send_json_string_to_solr(
    data: str, *, session: requests.Session | None = None
) -> None:
    """Index a JSON batch in every configured Solr collection; fail on errors."""
    base_url = os.getenv("SOLR_URL", "http://localhost:8983").rstrip("/")
    collections = os.getenv(
        "SOLR_EOSCPL_DATASET_COLS_NAME", "pl_all_collection pl_dataset"
    ).split()
    if not collections:
        raise RuntimeError("No Solr collections configured")
    client = session or requests
    for collection in collections:
        url = f"{base_url}/solr/{quote(collection, safe='')}/update?commitWithin=100"
        response = client.post(
            url,
            data=data.encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=int(os.getenv("MOST_WIEDZY_TIMEOUT", "60")),
        )
        response.raise_for_status()
        logger.info("Indexed batch in Solr collection %s", collection)


def run_pipeline(
    *,
    limit: int | None = None,
    batch_size: int | None = None,
    dry_run: bool = False,
    output: Path | None = None,
) -> int:
    """Fetch, transform, optionally save, and index all selected records."""
    size = batch_size or _positive_int("MOST_WIEDZY_BATCH_SIZE", 500)
    total = 0
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
    output_handle = output.open("w", encoding="utf-8") if output else None
    try:
        if output_handle:
            output_handle.write("[")
        first = True
        for records in iter_transformed_batches(batch_size=size, limit=limit):
            if output_handle:
                if not first:
                    output_handle.write(",\n")
                output_handle.write(
                    json.dumps(records, ensure_ascii=False, default=str)[1:-1]
                )
                first = False
            if not dry_run:
                send_json_string_to_solr(
                    json.dumps(records, ensure_ascii=False, default=str)
                )
            total += len(records)
        if output_handle:
            output_handle.write("]\n")
    finally:
        if output_handle:
            output_handle.close()
    logger.info("Finished: %d records %s", total, "(dry-run)" if dry_run else "indexed")
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, help="Maximum number of source records")
    parser.add_argument(
        "--batch-size", type=int, default=_positive_int("MOST_WIEDZY_BATCH_SIZE", 500)
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and transform without sending to Solr",
    )
    parser.add_argument(
        "--output", type=Path, help="Save transformed JSON records to this path"
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be greater than zero")
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    run_pipeline(
        limit=args.limit,
        batch_size=args.batch_size,
        dry_run=args.dry_run,
        output=args.output,
    )


if __name__ == "__main__":
    main()
