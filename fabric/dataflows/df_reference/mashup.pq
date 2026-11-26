section Section1;

[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "taxi_zone_shapes_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared taxi_zone_shapes = let
    Response = Json.Document(
        Web.Contents(
            "https://data.cityofnewyork.us",
            [RelativePath = "resource/8meu-9t5y.geojson", Query = [#"$limit" = "1000"]]
        )
    ),
    Rows = List.Transform(
        Response[features],
        (feature) =>
            let
                Properties = feature[properties],
                ZoneId = Record.FieldOrDefault(Properties, "locationid", Record.FieldOrDefault(Properties, "location_id"))
            in
                [
                    zone_id = Number.From(ZoneId),
                    geometry_json = Text.FromBinary(Json.FromValue(feature[geometry]), TextEncoding.Utf8)
                ]
    ),
    Output = Table.FromRecords(Rows, type table [zone_id = Int64.Type, geometry_json = text])
in
    Output;

shared taxi_zone_shapes_DataDestination = let
    Source = Lakehouse.Contents([CreateNavigationProperties = false, EnableFolding = false]),
    Workspace = Source{[workspaceId = "{{workspace_id}}"]}[Data],
    Target = Workspace{[lakehouseId = "{{lh_bronze_id}}"]}[Data],
    Output = Target{[Id = "taxi_zone_shapes", ItemKind = "Table"]}?[Data]?
in
    Output;
