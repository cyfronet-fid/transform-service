"""Harvest the related ROHub OAI-PMH sets and index them in Solr."""

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests

from eosc_pl.oai_pmh.common.logging_conf import setup_logging
from eosc_pl.oai_pmh.rohub.harvester import harvest
from eosc_pl.oai_pmh.rohub.sender import send_to_solr_collections

setup_logging()
logger = logging.getLogger("rohub.pipeline")

SOLR_COLLECTIONS_BY_SET = {
    "jupyter-notebook_data": ("pl_all_collection", "pl_software"),
    "data-cube_data": ("pl_all_collection", "pl_dataset"),
    "ro-crate_data": ("pl_all_collection", "pl_research_object"),
}
HARVEST_ORDER = (
    "jupyter-notebook_data",
    "data-cube_data",
    "ro-crate_data",
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Harvest related ROHub resources in one pipeline"
    )
    parser.add_argument(
        "--from-date",
        help="Inclusive OAI datestamp (YYYY-MM-DD or YYYY-MM-DDThh:mm:ssZ)",
    )
    parser.add_argument(
        "--until-date",
        help="Inclusive OAI datestamp (YYYY-MM-DD or YYYY-MM-DDThh:mm:ssZ)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of records per resource set",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("eosc_pl/output/rohub"),
        help="Directory for source and mapped JSON files",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Harvest and save JSON files without sending records to Solr",
    )
    parser.add_argument(
        "--collection-prefix",
        choices=("pl_", "beta_pl_"),
        default="pl_",
        help="Collection prefix to use (default: pl_)",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    run_date = datetime.now(timezone.utc).date().isoformat()
    related_identifiers_set: set[str] = set()
    outputs: list[tuple[str, Path, Path, int]] = []

    try:
        for set_spec in HARVEST_ORDER:
            logger.info("Harvesting ROHub set: %s", set_spec)
            source_path = args.output_dir / f"{set_spec}_{run_date}.json"
            count, source_path, mapped_path = harvest(
                source_path,
                set_spec=set_spec,
                from_date=args.from_date,
                until_date=args.until_date,
                max_records=args.limit,
                related_identifiers_set=related_identifiers_set,
            )
            outputs.append((set_spec, source_path, mapped_path, count))
            logger.info("Saved %d %s records to %s", count, set_spec, mapped_path)
    except requests.exceptions.RequestException as error:
        url = error.request.url if error.request else "the ROHub endpoint"
        logger.error("ROHub harvest failed for %s: %s", url, error)
        raise SystemExit(1) from error

    logger.info(
        "Collected %d related identifiers from Jupyter notebooks and data cubes",
        len(related_identifiers_set),
    )

    if args.dry_run:
        logger.info("Dry run: skipping Solr upload.")
        return

    try:
        for set_spec, _, mapped_path, count in outputs:
            collections = [
                args.collection_prefix + name.removeprefix("pl_")
                for name in SOLR_COLLECTIONS_BY_SET[set_spec]
            ]
            logger.info(
                "Sending %d %s records to %s",
                count,
                set_spec,
                ", ".join(collections),
            )
            send_to_solr_collections(mapped_path, collections=collections)
    except (OSError, ValueError, RuntimeError) as error:
        logger.error("Solr upload failed: %s", error)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
