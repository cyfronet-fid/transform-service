def harvest_doi_and_url(df):
    """Extract DOI and construct DOI URL."""
    df["doi"] = df["doi"].astype(str)  # Ensure DOI values are strings
    df["url"] = df["doi"].apply(
        lambda doi: f"https://doi.org/{doi}" if doi and doi != "None" else None
    )
    return df
