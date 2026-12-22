from pandas import DataFrame


def harvest_funder(df: DataFrame) -> DataFrame:
    """Harvest funder names as a list of strings from the 'name' field in 'institution'."""

    def get_funders(institution):
        if institution and isinstance(institution, dict):
            name_en = institution.get("name", {}).get("en")
            name_pl = institution.get("name", {}).get("pl")

            # Create list of names, preferring 'en' over 'pl'
            funders = []
            if name_en:
                funders.append(name_en)
            elif name_pl:
                funders.append(name_pl)
            return funders
        return []

    df["funder"] = df["institution"].apply(get_funders)
    return df
