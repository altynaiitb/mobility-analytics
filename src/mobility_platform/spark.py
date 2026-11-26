from pyspark.sql import SparkSession


def configure(spark: SparkSession) -> SparkSession:
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    spark.conf.set("spark.sql.ansi.enabled", "false")
    spark.conf.set("spark.databricks.delta.properties.defaults.enableDeletionVectors", "false")
    return spark
