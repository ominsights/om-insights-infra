# components/dynamodb_builder.py

from aws_cdk import (
    aws_dynamodb as dynamodb,
    RemovalPolicy,
    CfnOutput
)
from constructs import Construct


def build_file_metadata_table(scope: Construct, config: dict, lambda_role) -> dynamodb.ITable:
    """
    Creates or reuses the main file metadata table.
    Grants read/write access to the provided Lambda role.
    """
    table_name = config["table_name"]

    try:
        existing = dynamodb.Table.from_table_name(scope, "ExistingFileMetadataTable", table_name)
        CfnOutput(scope, "DynamoDBTableStatus", value=f"Reusing existing table: {table_name}")
        return existing
    except Exception:
        read = config["dynamodb_read_capacity"]
        write = config["dynamodb_write_capacity"]
        min_cap = config["dynamodb_min_scaling"]
        max_cap = config["dynamodb_max_scaling"]

        table = dynamodb.Table(
            scope,
            "FileProcessingMetadata",
            table_name=table_name,
            partition_key=dynamodb.Attribute(name="business_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="file_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PROVISIONED,
            read_capacity=read,
            write_capacity=write,
            removal_policy=RemovalPolicy.RETAIN,
            time_to_live_attribute="ttl"
        )

        # Auto-scaling
        table.auto_scale_read_capacity(min_capacity=min_cap, max_capacity=max_cap)\
            .scale_on_utilization(target_utilization_percent=70)
        table.auto_scale_write_capacity(min_capacity=min_cap, max_capacity=max_cap)\
            .scale_on_utilization(target_utilization_percent=70)

        # GSI and LSI
        table.add_global_secondary_index(
            index_name="RegionTierIndex",
            partition_key=dynamodb.Attribute(name="region_tier", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="upload_timestamp", type=dynamodb.AttributeType.NUMBER),
            projection_type=dynamodb.ProjectionType.ALL
        )
        table.add_local_secondary_index(
            index_name="FileTypeIndex",
            sort_key=dynamodb.Attribute(name="file_type", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL
        )

        table.grant_read_write_data(lambda_role)
        CfnOutput(scope, "DynamoDBTableStatus", value=f"Created new table: {table_name}")
        return table


def build_processing_tables(scope: Construct, config: dict, lambda_role) -> dict:
    """
    Dynamically creates processing DynamoDB tables listed under config['tables'].
    """
    tables = {}
    table_names = config.get("tables", [])
    if not table_names:
        raise ValueError("No table names found in config under 'tables'")

    read = config.get("dynamodb_read_capacity", 5)
    write = config.get("dynamodb_write_capacity", 5)
    min_cap = config.get("dynamodb_min_scaling", 5)
    max_cap = config.get("dynamodb_max_scaling", 100)

    for name in table_names:
        full_name = f"om-insights-{name}-table"
        try:
            existing = dynamodb.Table.from_table_name(scope, f"Existing{name.capitalize()}Table", full_name)
            tables[name] = existing
            CfnOutput(scope, f"{name.capitalize()}TableStatus", value=f"Reusing existing table: {full_name}")
        except Exception:
            table = dynamodb.Table(
                scope,
                f"{name.capitalize()}Table",
                table_name=full_name,
                partition_key=dynamodb.Attribute(name="business_id", type=dynamodb.AttributeType.STRING),
                sort_key=dynamodb.Attribute(name="timestamp", type=dynamodb.AttributeType.STRING),
                billing_mode=dynamodb.BillingMode.PROVISIONED,
                read_capacity=read,
                write_capacity=write,
                removal_policy=RemovalPolicy.RETAIN,
                time_to_live_attribute="ttl"
            )

            table.auto_scale_read_capacity(min_capacity=min_cap, max_capacity=max_cap)\
                .scale_on_utilization(target_utilization_percent=70)
            table.auto_scale_write_capacity(min_capacity=min_cap, max_capacity=max_cap)\
                .scale_on_utilization(target_utilization_percent=70)

            table.add_global_secondary_index(
                index_name="RegionTierIndex",
                partition_key=dynamodb.Attribute(name="region_tier", type=dynamodb.AttributeType.STRING),
                sort_key=dynamodb.Attribute(name="upload_timestamp", type=dynamodb.AttributeType.NUMBER),
                projection_type=dynamodb.ProjectionType.ALL
            )

            table.add_local_secondary_index(
                index_name="FileTypeIndex",
                sort_key=dynamodb.Attribute(name="file_type", type=dynamodb.AttributeType.STRING),
                projection_type=dynamodb.ProjectionType.ALL
            )

            table.grant_read_write_data(lambda_role)
            CfnOutput(scope, f"{name.capitalize()}TableStatus", value=f"Created new table: {full_name}")
            tables[name] = table

        CfnOutput(scope, f"{name.capitalize()}TableName", value=tables[name].table_name)

    return tables
