from pandas import DataFrame


def harvest_title(df: DataFrame) -> DataFrame:
    """Create title column as a list with non-null values from 'pl' and 'en'."""
    df["title"] = df["name"].apply(
        lambda name: (
            [
                name.get("pl") if name.get("pl") else None,
                name.get("en") if name.get("en") else None,
            ]
            if isinstance(name, dict)
            else []
        )
    )
    # Remove None values from the lists
    df["title"] = df["title"].apply(lambda x: [i for i in x if i is not None])

    return df
