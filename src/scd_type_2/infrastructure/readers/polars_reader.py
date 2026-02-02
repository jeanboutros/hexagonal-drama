from scd_type_2.core.abc.processing import DataReader, DatasetSourceType
import polars as pl
import pyarrow as pa
from pyarrow.dataset import dataset


class PolarsCSVReader(DataReader):
    """Data reader implementation using Polars for CSV files."""

    _try_parse_dates: bool = True

    def read_as_polars(self, source: DatasetSourceType) -> pl.DataFrame:
        """Read a CSV file into a Polars DataFrame.

        Args:
            source: Path to the CSV file.
        Returns:
            Polars DataFrame containing the data from the CSV file.
        """
        return pl.read_csv(source, try_parse_dates=self._try_parse_dates)

    def read(self, source: DatasetSourceType) -> pa.Table:
        """Read a CSV file into a Polars DataFrame.

        Args:
            source: Path to the CSV file.
        Returns:
            Polars DataFrame containing the data from the CSV file.
        """
        return self.read_as_polars(source).to_arrow()

    def read_schema(self, source: DatasetSourceType) -> pa.Schema:
        """Read the schema of a CSV file without loading the full data.

        Args:
            source: Path to the CSV file.
        Returns:
            PyArrow Schema representing the structure of the CSV file.
        """
        df = pl.read_csv(source, n_rows=0, try_parse_dates=self._try_parse_dates)
        return df.to_arrow().schema
