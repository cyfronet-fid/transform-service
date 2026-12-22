from pandas import DataFrame


def harvest_affiliation(df: DataFrame) -> DataFrame:
    """Harvest affiliation from the 'affiliation' field in 'authors'."""

    def get_affiliations(authors):
        if authors and isinstance(authors, list):
            affiliations = {
                author.get("affiliation")
                for author in authors
                if author.get("affiliation")
            }
            return list(affiliations)
        return []

    df["affiliation"] = df["authors"].apply(get_affiliations)
    return df
