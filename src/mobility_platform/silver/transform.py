from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def add_calendar_columns(frame: DataFrame, time_column: str) -> DataFrame:
    moment = F.col(time_column)
    enriched = (
        frame.withColumn("date", F.to_date(moment))
        .withColumn("date_key", F.date_format(moment, "yyyyMMdd").cast("int"))
        .withColumn("year", F.year(moment))
        .withColumn("month", F.month(moment))
        .withColumn("day_of_week", F.dayofweek(moment))
        .withColumn("is_weekend", F.dayofweek(moment).isin(1, 7))
    )
    if dict(frame.dtypes)[time_column] != "timestamp":
        return enriched
    hour = F.hour(moment)
    return enriched.withColumn("hour", hour).withColumn(
        "is_rush_hour", ~F.col("is_weekend") & (hour.between(7, 9) | hour.between(16, 18))
    )


def standardize(frame: DataFrame, dataset: dict) -> DataFrame:
    for name, expression in dataset["derived"].items():
        frame = frame.withColumn(name, F.expr(expression))
    for condition in dataset["filters"]:
        frame = frame.filter(F.expr(condition))
    frame = frame.dropDuplicates(dataset["keys"]).drop("_file_month")
    time_column = dataset["time_column"]
    if time_column:
        frame = add_calendar_columns(frame, time_column)
    if "pickup_month" in dataset["partition_by"]:
        frame = frame.withColumn("pickup_month", F.date_format(time_column, "yyyy-MM"))
    return frame
