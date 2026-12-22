from pandas import DataFrame


def harvest_language(df: DataFrame) -> DataFrame:
    """Harvest language from the 'engValue' field in 'datasetLanguage'."""

    def get_language(dataset_language):
        if dataset_language and isinstance(dataset_language, dict):
            return dataset_language.get("engValue", None)
        return None

    df["language"] = df["datasetLanguage"].apply(get_language)
    return df
