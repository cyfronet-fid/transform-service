from pandas import DataFrame


def harvest_keywords(df: DataFrame) -> DataFrame:
    """Harvest and combine keywords from 'pl' and 'en' fields, removing duplicates."""

    def combine_keywords(keywords):
        if keywords is None:  # If 'keywords' is None, default to an empty dictionary
            keywords = {}
        pl_keywords = keywords.get("pl", [])
        en_keywords = keywords.get("en", [])

        # Ensure pl_keywords and en_keywords are always lists
        if not isinstance(pl_keywords, list):
            pl_keywords = []
        if not isinstance(en_keywords, list):
            en_keywords = []

        combined_keywords = list(
            set(pl_keywords + en_keywords)
        )  # Combine and remove duplicates
        return combined_keywords

    df["keywords"] = df["keywords"].apply(combine_keywords)
    return df
