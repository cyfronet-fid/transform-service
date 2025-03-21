from pandas import DataFrame


def harvest_license(df: DataFrame) -> DataFrame:
    """Harvest license from the 'symbol' field in 'fileLicense'."""

    def get_license(file_license):
        if file_license and isinstance(file_license, dict):
            return file_license.get("symbol", None)
        return None

    df["license"] = df["fileLicense"].apply(get_license)
    return df
