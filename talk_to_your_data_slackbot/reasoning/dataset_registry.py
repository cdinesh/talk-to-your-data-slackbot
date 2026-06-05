"""Register all semantic datasets with PandasAI for multi-table analytics."""

from __future__ import annotations

from typing import Any

import pandasai as pai

from talk_to_your_data_slackbot.data.database_url import (
    parse_postgres_connection,
    resolve_database_url,
)
from talk_to_your_data_slackbot.data.semantic import DatasetDefinition, SemanticCatalog


def _pai_path_from_source(source: str) -> str:
    if "/" in source:
        return source
    if "." in source:
        schema, table = source.split(".", 1)
        return f"{schema}/{table}"
    return f"public/{source}"


def _table_name_from_source(source: str) -> str:
    if "." in source:
        return source.split(".")[-1]
    if "/" in source:
        return source.split("/")[-1]
    return source


def _build_description(dataset: DatasetDefinition) -> str:
    parts = [dataset.description.strip() or f"Dataset {dataset.id}"]

    join_lines: list[str] = []
    for field in dataset.fields:
        related = field.get("related_table")
        if not related:
            continue
        name = field.get("name", "")
        related_field = field.get("related_field", name)
        join_lines.append(f"{name} -> {related}.{related_field}")

    if join_lines:
        parts.append("Join context:\n" + "\n".join(join_lines))

    if dataset.golden_queries:
        examples = [
            f"- {item.get('name', 'query')}: {item.get('description', '').strip()}"
            for item in dataset.golden_queries[:4]
            if item.get("description")
        ]
        if examples:
            parts.append("Example analytics:\n" + "\n".join(examples))

    return "\n\n".join(parts)


_PANDASAI_TYPE_MAP = {
    "date": "datetime",
    "datetime": "datetime",
    "numeric": "float",
    "number": "float",
    "int": "integer",
    "integer": "integer",
    "float": "float",
    "string": "string",
    "boolean": "boolean",
}


def _map_column_type(raw_type: str | None) -> str:
    if not raw_type:
        return "string"
    return _PANDASAI_TYPE_MAP.get(raw_type.lower(), "string")


def _map_columns(dataset: DatasetDefinition) -> list[dict[str, Any]]:
    columns: list[dict[str, Any]] = []
    for field in dataset.fields:
        name = field.get("name")
        if not name:
            continue
        mapped: dict[str, Any] = {
            "name": name,
            "type": _map_column_type(field.get("type")),
            "description": field.get("description", ""),
        }
        if field.get("role") == "dimension":
            mapped["description"] = f"{mapped['description']} (groupable dimension)".strip()
        columns.append(mapped)
    return columns


def _register_dataset(dataset: DatasetDefinition, connection: dict[str, Any]) -> Any:
    path = _pai_path_from_source(dataset.source)
    try:
        return pai.load(path)
    except Exception:
        create_kwargs: dict[str, Any] = {
            "path": path,
            "description": _build_description(dataset),
            "source": {
                "type": "postgres",
                "table": dataset.table or _table_name_from_source(dataset.source),
                "connection": connection,
            },
        }
        columns = _map_columns(dataset)
        if columns:
            create_kwargs["columns"] = columns
        return pai.create(**create_kwargs)


def register_all_datasets(catalog: SemanticCatalog) -> list[Any]:
    """Load or create PandasAI datasets for every entry in the semantic catalog."""
    connection = parse_postgres_connection(resolve_database_url())
    datasets = catalog.list_datasets()
    return [_register_dataset(dataset, connection) for dataset in datasets]
