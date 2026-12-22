from pandas import DataFrame


def harvest_publication_year(df: DataFrame) -> DataFrame:
    """Harvest publication year."""
    df["publication_year"] = df["publicationYear"]
    return df
