section Section1;

shared MonthsToLoad = {{months_to_load}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared LagMonths = {{lag_months}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared OpenAqApiKey = "{{openaq_api_key}}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true];

shared StartDate = let
    Today = DateTime.Date(DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
    Start = Date.StartOfMonth(Date.AddMonths(Today, -(LagMonths + MonthsToLoad - 1)))
in
    Start;

shared OpenAqRequest = (path as text, query as record, attempt as number) as record =>
let
    Delay = if attempt = 0 then #duration(0, 0, 0, 1.1) else #duration(0, 0, 1, 0),
    Response = Function.InvokeAfter(
        () => Web.Contents(
            "https://api.openaq.org",
            [
                RelativePath = path,
                Query = query,
                Headers = [#"X-API-Key" = OpenAqApiKey],
                ManualStatusHandling = {408, 429, 500, 502, 503, 504},
                IsRetry = attempt > 0
            ]
        ),
        Delay
    ),
    Status = Value.Metadata(Response)[Response.Status],
    Result =
        if Status = 200 then Json.Document(Response)
        else if attempt < 5 then @OpenAqRequest(path, query, attempt + 1)
        else error "OpenAQ request failed with status " & Number.ToText(Status)
in
    Result;

shared OpenAqPages = (path as text, query as record) as list =>
let
    Fetch = (page as number) as list =>
        OpenAqRequest(path, query & [limit = "1000", page = Number.ToText(page)], 0)[results],
    Pages = List.Generate(
        () => [Page = 1, Rows = Fetch(1)],
        each [Rows] <> null,
        each [
            Page = [Page] + 1,
            Rows = if List.Count([Rows]) < 1000 then null else Fetch([Page] + 1)
        ],
        each [Rows]
    )
in
    List.Combine(Pages);

[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "openaq_hourly_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared openaq_hourly = let
    From = Date.ToText(StartDate, "yyyy-MM-dd") & "T00:00:00Z",
    Locations = OpenAqPages("v3/locations", [bbox = "-74.2591,40.4774,-73.7004,40.9176"]),
    Active = List.Select(
        Locations,
        each [isMonitor] and [datetimeLast]? <> null and Date.From(DateTimeZone.FromText([datetimeLast][utc])) >= StartDate
    ),
    Sensors = List.Combine(
        List.Transform(
            Active,
            (location) => List.Transform(
                List.Select(location[sensors], each List.Contains({"pm25", "no2", "o3"}, [parameter][name])),
                (sensor) => [
                    location_id = location[id],
                    location_name = location[name],
                    latitude = location[coordinates][latitude],
                    longitude = location[coordinates][longitude],
                    sensor_id = sensor[id],
                    parameter = sensor[parameter][name],
                    unit = sensor[parameter][units]
                ]
            )
        )
    ),
    Readings = List.Combine(
        List.Transform(
            Sensors,
            (sensor) => List.Transform(
                OpenAqPages(
                    "v3/sensors/" & Number.ToText(sensor[sensor_id], "F0") & "/hours",
                    [datetime_from = From]
                ),
                (reading) => sensor & [
                    datetime_utc = DateTimeZone.RemoveZone(
                        DateTimeZone.SwitchZone(DateTimeZone.FromText(reading[period][datetimeFrom][utc]), 0)
                    ),
                    value = reading[value]
                ]
            )
        )
    ),
    Output = Table.FromRecords(
        Readings,
        type table [
            location_id = Int64.Type,
            location_name = nullable text,
            latitude = nullable number,
            longitude = nullable number,
            sensor_id = Int64.Type,
            parameter = text,
            unit = text,
            datetime_utc = datetime,
            value = nullable number
        ]
    )
in
    Output;

shared openaq_hourly_DataDestination = let
    Source = Lakehouse.Contents([CreateNavigationProperties = false, EnableFolding = false]),
    Workspace = Source{[workspaceId = "{{workspace_id}}"]}[Data],
    Target = Workspace{[lakehouseId = "{{lh_bronze_id}}"]}[Data],
    Output = Target{[Id = "openaq_hourly", ItemKind = "Table"]}?[Data]?
in
    Output;
