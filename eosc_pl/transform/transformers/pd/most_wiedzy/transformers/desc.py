from pandas import DataFrame


def harvest_description(df: DataFrame) -> DataFrame:
    """Harvest description from 'openResearchDataGeneralSearch' and create a list of strings."""

    # There is "description" field in the dataset, but it is empty.
    def clean_description(description: str) -> str:
        """Remove '=== SET DESCRIPTION===' from the beginning of the description if it exists."""
        if description and description.startswith("=== SET DESCRIPTION==="):
            return description.replace("=== SET DESCRIPTION===", "").strip()
        return description

    df["description"] = df["openResearchDataGeneralSearch"].apply(
        lambda x: (
            [clean_description(x["en"])]
            if x and x.get("en")
            else [] + [clean_description(x["pl"])] if x and x.get("pl") else []
        )
    )

    return df
