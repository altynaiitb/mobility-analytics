section Section1;

shared MonthsToLoad = {{months_to_load}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared LagMonths = {{lag_months}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared StartDate = let
    Today = DateTime.Date(DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
    Start = Date.StartOfMonth(Date.AddMonths(Today, -(LagMonths + MonthsToLoad - 1)))
in
    Start;

[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "weather_hourly_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared weather_hourly = let
    Today = DateTime.Date(DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
    Boroughs = {
        [borough = "Manhattan", latitude = "40.7831", longitude = "-73.9712"],
        [borough = "Brooklyn", latitude = "40.6782", longitude = "-73.9442"],
        [borough = "Queens", latitude = "40.7282", longitude = "-73.7949"],
        [borough = "Bronx", latitude = "40.8448", longitude = "-73.8648"],
        [borough = "Staten Island", latitude = "40.5795", longitude = "-74.1502"],
        [borough = "EWR", latitude = "40.6895", longitude = "-74.1745"]
    },
    Fields = {"time", "temperature_2m", "relative_humidity_2m", "precipitation", "snowfall", "wind_speed_10m"},
    Fetch = (place as record) as table =>
        let
            Response = Json.Document(
                Web.Contents(
                    "https://archive-api.open-meteo.com",
                    [
                        RelativePath = "v1/archive",
                        Query = [
                            latitude = place[latitude],
                            longitude = place[longitude],
                            start_date = Date.ToText(StartDate, "yyyy-MM-dd"),
                            end_date = Date.ToText(Date.AddDays(Today, -6), "yyyy-MM-dd"),
                            hourly = Text.Combine(List.Skip(Fields, 1), ","),
                            timezone = "America/New_York"
                        ]
                    ]
                )
            ),
            Columns = List.Transform(Fields, each Record.Field(Response[hourly], _)),
            Hourly = Table.FromColumns(Columns, Fields),
            Named = Table.AddColumn(Hourly, "borough", each place[borough], type text)
        in
            Named,
    Combined = Table.Combine(List.Transform(Boroughs, Fetch)),
    Renamed = Table.RenameColumns(Combined, {{"time", "observed_at"}}),
    Output = Table.TransformColumnTypes(
        Renamed,
        {
            {"observed_at", type datetime},
            {"temperature_2m", type number},
            {"relative_humidity_2m", type number},
            {"precipitation", type number},
            {"snowfall", type number},
            {"wind_speed_10m", type number},
            {"borough", type text}
        },
        "en-US"
    )
in
    Output;

shared weather_hourly_DataDestination = let
    Source = Lakehouse.Contents([CreateNavigationProperties = false, EnableFolding = false]),
    Workspace = Source{[workspaceId = "{{workspace_id}}"]}[Data],
    Target = Workspace{[lakehouseId = "{{lh_bronze_id}}"]}[Data],
    Output = Target{[Id = "weather_hourly", ItemKind = "Table"]}?[Data]?
in
    Output;
