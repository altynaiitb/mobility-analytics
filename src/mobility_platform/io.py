from dataclasses import dataclass

from pyspark.sql import DataFrame, SparkSession


@dataclass(frozen=True)
class Lakehouse:
    spark: SparkSession
    root: str
    table_format: str = "delta"

    def path(self, relative: str) -> str:
        return f"{self.root.rstrip('/')}/{relative}"

    def read_table(self, name: str) -> DataFrame:
        return self.spark.read.format(self.table_format).load(self.path(f"Tables/{name}"))

    def write_table(self, frame: DataFrame, name: str, partition_by: list[str] | None = None) -> None:
        writer = frame.write.format(self.table_format).mode("overwrite").option("overwriteSchema", "true")
        if partition_by:
            writer = writer.partitionBy(*partition_by)
        writer.save(self.path(f"Tables/{name}"))

    def list_files(self, relative: str, extension: str) -> list[str]:
        jvm = self.spark.sparkContext._jvm
        directory = jvm.org.apache.hadoop.fs.Path(self.path(relative))
        file_system = directory.getFileSystem(self.spark.sparkContext._jsc.hadoopConfiguration())
        paths = (status.getPath().toString() for status in file_system.listStatus(directory))
        return sorted(path for path in paths if path.lower().endswith(f".{extension}"))
