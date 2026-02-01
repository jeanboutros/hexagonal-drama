from abc import ABC, abstractmethod
from typing import Any, Literal, Protocol
import pyarrow as pa
from pathlib import Path

DatasetSourceType = str | Path
WriteMode = Literal["overwrite", "append", "ignore", "error"] | None


class DataReader(Protocol):
    def read(self, source: DatasetSourceType) -> pa.Table: ...


class DataWriter(Protocol):
    def write(
        self, data: pa.Table, destination: DatasetSourceType, mode: WriteMode = None
    ) -> None: ...


class DataFrameAdapter[NativeType](ABC):
    @abstractmethod
    def to_arrow(self, data: NativeType) -> pa.Table: ...

    @abstractmethod
    def from_arrow(self, table: pa.Table) -> NativeType: ...
