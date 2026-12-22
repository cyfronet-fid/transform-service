# pylint: disable=invalid-name, line-too-long
"""Most Wiedzy Dataset Transformer"""

from logging import getLogger

from pandas import DataFrame

from eosc_pl.transform.transformers.pd.base.base import BaseDataverseTransformer
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.affiliation import (
    harvest_affiliation,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.authors import (
    harvest_author_names,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.desc import (
    harvest_description,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.doi_url import (
    harvest_doi_and_url,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.funder import (
    harvest_funder,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.keywords import (
    harvest_keywords,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.language import (
    harvest_language,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.license import (
    harvest_license,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.publication_year import (
    harvest_publication_year,
)
from eosc_pl.transform.transformers.pd.most_wiedzy.transformers.title import (
    harvest_title,
)

logger = getLogger(__name__)

DATASET = "DATASET"

AUTHOR_NAMES = "author_names"
KEYWORDS = "keywords"
AUTHOR_NAMES_TG = "author_names_tg"
KEYWORDS_TG = "keywords_tg"
SUBJECTS = "subjects"
"""
Redirection is created:
https://mostwiedzy.pl/en/open-research-data/
3d-path-following-with-articulated-6dof-robot-and-tof-sensors-control-software-and-experimental-data,
130070948148184
-0
BASE URL + slug + originalId + -0
"""


class DatasetTransformer(BaseDataverseTransformer):
    """Transformer used to transform training resources"""

    def __init__(self):
        self.type = DATASET.lower()

        super().__init__(self.type, self.cols_to_drop, self.cols_to_rename)

    def transform(self, df: DataFrame) -> DataFrame:
        """Apply df transformations"""

        df["type"] = ["dataset"] * len(df)
        df["datasource_pids"] = [["eosc.gdansk_tech.most"]] * len(df)
        df["country"] = [["PL"]] * len(df)
        df["author_names"] = harvest_author_names(df)
        harvest_doi_and_url(df)
        harvest_title(df)
        harvest_description(df)
        harvest_publication_year(df)
        harvest_keywords(df)
        harvest_license(df)
        harvest_language(df)
        harvest_affiliation(df)
        harvest_funder(df)

        self.add_tg_fields(df)

        return df.reindex(sorted(df.columns), axis=1)

    def cast_columns(self, df: DataFrame) -> DataFrame:
        """Cast columns"""
        # String -> array
        # self.map_str_to_arr(df, ["title", "url", "description", "doi"])

        return df

    @property
    def cols_to_drop(self) -> list | None:
        """Drop those columns from the dataframe"""
        return [
            "addedBy",
        ]

    @property
    def cols_to_rename(self) -> dict[str, str] | None:
        """Columns to rename. Keys are mapped to the values"""
        # return {
        #     "name": "title",
        # }

    @staticmethod
    def add_tg_fields(df: DataFrame) -> None:
        """Add text_general fields"""
        df[AUTHOR_NAMES_TG] = df["author_names"]
        df[KEYWORDS_TG] = df[KEYWORDS]
