section Section1;

shared MonthsToLoad = {{months_to_load}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared LagMonths = {{lag_months}} meta [IsParameterQuery = true, Type = "Number", IsParameterQueryRequired = true];

shared StartDate = let
    Today = DateTime.Date(DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
    Start = Date.StartOfMonth(Date.AddMonths(Today, -(LagMonths + MonthsToLoad - 1)))
in
    Start;

[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "worldbank_gdp_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared worldbank_gdp = let
    Response = Json.Document(
        Web.Contents(
            "https://api.worldbank.org",
            [
                RelativePath = "v2/country/USA;EMU;WLD/indicator/NY.GDP.MKTP.CD",
                Query = [format = "json", per_page = "1000"]
            ]
        )
    ),
    Rows = List.Transform(
        Response{1},
        each [
            country_code = [countryiso3code],
            country_name = [country][value],
            year = Number.FromText([date]),
            gdp_usd = [value]
        ]
    ),
    Output = Table.FromRecords(
        Rows,
        type table [
            country_code = text,
            country_name = text,
            year = Int64.Type,
            gdp_usd = nullable number
        ]
    )
in
    Output;

shared worldbank_gdp_DataDestination = let
    Source = Lakehouse.Contents([CreateNavigationProperties = false, EnableFolding = false]),
    Workspace = Source{[workspaceId = "{{workspace_id}}"]}[Data],
    Target = Workspace{[lakehouseId = "{{lh_bronze_id}}"]}[Data],
    Output = Target{[Id = "worldbank_gdp", ItemKind = "Table"]}?[Data]?
in
    Output;

[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "ecb_fx_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared ecb_fx = let
    Response = Web.Contents(
        "https://data-api.ecb.europa.eu",
        [
            RelativePath = "service/data/EXR/D.USD.EUR.SP00.A",
            Query = [
                format = "csvdata",
                startPeriod = Date.ToText(Date.AddDays(StartDate, -14), "yyyy-MM-dd")
            ]
        ]
    ),
    Csv = Csv.Document(Response, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Csv, [PromoteAllScalars = true]),
    Selected = Table.SelectColumns(Promoted, {"TIME_PERIOD", "OBS_VALUE"}),
    Output = Table.TransformColumnTypes(Selected, {{"TIME_PERIOD", type date}, {"OBS_VALUE", type number}}, "en-US")
in
    Output;

shared ecb_fx_DataDestination = let
    Source = Lakehouse.Contents([CreateNavigationProperties = false, EnableFolding = false]),
    Workspace = Source{[workspaceId = "{{workspace_id}}"]}[Data],
    Target = Workspace{[lakehouseId = "{{lh_bronze_id}}"]}[Data],
    Output = Target{[Id = "ecb_fx", ItemKind = "Table"]}?[Data]?
in
    Output;
