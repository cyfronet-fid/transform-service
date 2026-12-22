from pandas import DataFrame


def harvest_author_names(df: DataFrame) -> list[list[str]]:
    """Create author names column from 'authors' nested field"""
    author_column = []

    for row in df["authors"]:
        raw_author_row = []
        for author in row:
            if "name" in author:
                raw_author_row.append(author["name"])
        author_column.append(list(set(raw_author_row)))  # Remove duplicates

    return author_column
