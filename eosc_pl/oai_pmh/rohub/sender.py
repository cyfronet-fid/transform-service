import json
import logging
from pathlib import Path

from tqdm import tqdm

from eosc_pl.oai_pmh import settings
from eosc_pl.oai_pmh.common.utils import chunk_iterable, load_ndjson
from eosc_pl.oai_pmh.sender import send_batch_to_solr

logger = logging.getLogger(__name__)


def load_records(path):
    """Load a JSON array or NDJSON file containing Solr documents."""
    path_obj = Path(path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Record file not found: {path}")

    if path_obj.suffix.lower() == ".json":
        with path_obj.open(encoding="utf-8") as source:
            records = json.load(source)
        if not isinstance(records, list) or any(
            not isinstance(record, dict) for record in records
        ):
            raise ValueError(f"Expected a JSON array of records in {path}")
        return records
    return list(load_ndjson(path_obj))


def send_to_solr_collections(path, collections=None):
    """Send records from JSON or NDJSON to configured or explicitly selected collections."""
    records = load_records(path)
    total = len(records)
    logger.info(f"Found {total} records to send from {path}")

    for collection in collections or settings.SOLR_COLLECTION_LIST:
        logger.info(f"Sending to Solr collection: {collection}")
        for batch_number, batch in enumerate(
            tqdm(
                chunk_iterable(records, settings.BATCH_SIZE),
                total=(total + settings.BATCH_SIZE - 1) // settings.BATCH_SIZE,
            ),
            start=1,
        ):
            success = send_batch_to_solr(batch, collection)
            if not success:
                raise RuntimeError(
                    f"Failed to send batch {batch_number} to Solr collection {collection}"
                )
        logger.info(f"Finished sending to collection: {collection}")
    return total
