"""Harvest ROHub OAI-PMH records and retain both source and catalogue metadata."""

import json
import sys
from pathlib import Path
from typing import Any

from lxml import etree
from sickle import Sickle

from eosc_pl.oai_pmh.harvester import process_record

OAI_BASE_URL = "https://api.rohub.org/api/oai2d/"
METADATA_PREFIX = "oai_openaire"
DATASOURCE_PID = "eosc.psnc.rohub"
RESOURCE_TYPE_BY_SET = {
    "ro-crate_data": "research_object",
    "jupyter-notebook_data": "software",
    "data-cube_data": "dataset",
}


def _normalize_identifier(value: str) -> str:
    """Normalize identifiers for linking across ROHub resource records."""
    return value.strip().rstrip("/").casefold()


def _values(metadata: Any, *names: str) -> list[str]:
    """Find text values by local XML element name, independent of namespace."""
    if metadata is None:
        return []
    wanted = {name.casefold() for name in names}
    values = []
    for element in metadata.iter():
        if etree.QName(element).localname.casefold() in wanted:
            value = " ".join("".join(element.itertext()).split())
            if value and value not in values:
                values.append(value)
    return values


def _licenses(metadata: Any) -> tuple[str | None, str | None]:
    """Extract license name and URL from licenseCondition."""
    if metadata is None:
        return None, None

    for element in metadata.iter():
        if etree.QName(element).localname.casefold() == "licensecondition":
            license_name = " ".join("".join(element.itertext()).split()) or None
            license_url = element.get("uri")

            return license_name, license_url

    return None, None


def _funding_references(metadata: Any) -> dict[str, list[str]]:
    """Extract funding reference information."""
    result = {
        "funder_name": [],
        "funder_identifier": [],
        "award_number": [],
        "award_title": [],
    }

    if metadata is None:
        return result

    for reference in metadata.iter():
        if etree.QName(reference).localname.casefold() != "fundingreference":
            continue

        fields = {
            "funder_name": "fundername",
            "funder_identifier": "funderidentifier",
            "award_number": "awardnumber",
            "award_title": "awardtitle",
        }

        for output_field, xml_field in fields.items():
            for element in reference.iter():
                if etree.QName(element).localname.casefold() == xml_field:
                    value = " ".join("".join(element.itertext()).split())
                    if value and value not in result[output_field]:
                        result[output_field].append(value)

    return result


def _contributors(metadata: Any) -> list[dict[str, str]]:
    """Extract contributor names and their contributor types."""
    contributors = []

    if metadata is None:
        return contributors

    for element in metadata.iter():
        if etree.QName(element).localname.casefold() != "contributor":
            continue

        name = None

        for child in element.iter():
            if etree.QName(child).localname.casefold() == "contributorname":
                name = " ".join("".join(child.itertext()).split())
                break

        if name:
            # contributors.append({
            #     "name": name,
            #     "contributor_type": element.get("contributorType"),
            # })
            contributors.append(name)

    return contributors


def map_record(
    record: dict[str, Any],
    *,
    set_spec: str,
    related_identifiers_set: set[str] | None = None,
) -> dict[str, Any]:
    """Map useful OpenAIRE fields into EOSC PL dataset keys, retaining source data."""
    raw_xml = record.get("raw", "")
    try:
        root = etree.fromstring(raw_xml.encode("utf-8"))
    except (TypeError, ValueError, etree.XMLSyntaxError):
        root = None

    metadata_nodes = (
        root.xpath('.//*[local-name()="metadata"]/*') if root is not None else []
    )
    metadata = metadata_nodes[0] if metadata_nodes else None
    header = record.get("header") or {}
    identifier = header.get("identifier")
    datestamp = header.get("datestamp")
    if isinstance(identifier, list):
        identifier = identifier[0] if identifier else None

    title = _values(metadata, "title")
    descriptions = _values(metadata, "description", "abstract")
    creators = _values(metadata, "creator", "author")
    dates = _values(metadata, "date", "publicationdate", "issued")
    subjects = _values(metadata, "subject", "keyword")
    rights = [
        right.capitalize() for right in _values(metadata, "rights", "accessrights")
    ]
    size = _values(metadata, "size")
    license_name, license_url = _licenses(metadata)
    publisher = _values(metadata, "publisher")
    related_identifiers = _values(metadata, "relatedIdentifier")
    contributors = _contributors(metadata)
    funding = _funding_references(metadata)

    mapped_record = {
        "id": identifier,
        "title": title[0] if title else None,
        "datestamp": datestamp,
        "description": descriptions,
        "author_names": creators,
        "publication_date": dates[0] if dates else None,
        "type": RESOURCE_TYPE_BY_SET.get(set_spec, "research_object"),
        "subjects": subjects,
        "best_access_right": rights,
        "url": identifier,
        "datasource_pids": [DATASOURCE_PID],
        "node": "EOSC PL",
        "size": size,
        "publisher": publisher,
        "related_identifiers": related_identifiers,
        "license": license_name,
        "license_url": license_url,
        "provider": publisher,
        "contributors": contributors,
        "funder": funding["funder_name"],
        "funder_identifiers": funding["funder_identifier"],
        "award_numbers": funding["award_number"],
        "award_titles": funding["award_title"],
    }

    if set_spec == "ro-crate_data":
        mapped_record["research_object"] = "RO-Crate"
        linked_identifiers_set = related_identifiers_set or set()
        mapped_record["is_linked_to_other_entities"] = bool(
            identifier and _normalize_identifier(identifier) in linked_identifiers_set
        )

    return mapped_record


def harvest(
    output: str | Path,
    *,
    set_spec: str,
    from_date: str | None = None,
    until_date: str | None = None,
    max_records: int | None = None,
    base_url: str = OAI_BASE_URL,
    related_identifiers_set: set[str] | None = None,
) -> tuple[int, Path, Path]:
    """Harvest one OAI set into JSON, collecting entity links when requested."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    mapped_output = output.with_name(f"{output.stem}_mapped.json")
    client = Sickle(base_url, timeout=60)
    params: dict[str, Any] = {"metadataPrefix": METADATA_PREFIX, "set": set_spec}
    if from_date:
        params["from"] = from_date
    if until_date:
        params["until"] = until_date
    # Sickle performs the first HTTP request when ListRecords is created.
    # Do this before opening output files so a connection failure does not
    # truncate a previous successful harvest.
    records = client.ListRecords(**params)

    count = 0
    print(
        f"Starting ROHub harvest: {base_url} (set={set_spec}, metadataPrefix={METADATA_PREFIX})",
        file=sys.stderr,
        flush=True,
    )
    # Stream JSON arrays to disk as records arrive so large harvests don't need
    # to be held in memory. Both files remain valid JSON if the result is empty.
    with output.open("w", encoding="utf-8") as source_file, mapped_output.open(
        "w", encoding="utf-8"
    ) as mapped_file:
        source_file.write("[\n")
        mapped_file.write("[\n")
        try:
            # Sickle follows OAI-PMH resumption tokens while iterating ListRecords.
            for source in records:
                item = process_record(source)
                mapped_item = map_record(
                    item,
                    set_spec=set_spec,
                    related_identifiers_set=related_identifiers_set,
                )
                if related_identifiers_set is not None and set_spec in {
                    "jupyter-notebook_data",
                    "data-cube_data",
                }:
                    related_identifiers_set.update(
                        _normalize_identifier(identifier)
                        for identifier in mapped_item["related_identifiers"]
                        if identifier.strip()
                    )
                if count:
                    source_file.write(",\n")
                    mapped_file.write(",\n")
                source_file.write(json.dumps(item, ensure_ascii=False, indent=2))
                mapped_file.write(json.dumps(mapped_item, ensure_ascii=False, indent=2))
                count += 1
                if count % 100 == 0:
                    source_file.flush()
                    mapped_file.flush()
                    print(f"Harvested {count} records...", file=sys.stderr, flush=True)
                if max_records is not None and count >= max_records:
                    break
        finally:
            source_file.write("\n]\n")
            mapped_file.write("\n]\n")
    print(f"Harvest complete: {count} records", file=sys.stderr, flush=True)
    return count, output, mapped_output
