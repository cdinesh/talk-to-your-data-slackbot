"""Semantic model loader (YAML datasets)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class DatasetDefinition:
    id: str
    source: str
    keywords: list[str] = field(default_factory=list)
    description: str = ""
    table: str = ""
    fields: list[dict] = field(default_factory=list)
    golden_queries: list[dict] = field(default_factory=list)


def _derive_keywords(raw: dict, dataset_id: str) -> list[str]:
    """Build router keywords from symantic-layer style YAML when omitted."""
    keywords: set[str] = {dataset_id.lower()}
    if dataset_id.endswith("s"):
        keywords.add(dataset_id[:-1].lower())
    else:
        keywords.add(f"{dataset_id}s")

    for item in raw.get("fields", []):
        if name := item.get("name"):
            keywords.add(str(name).lower())
        if related := item.get("related_table"):
            keywords.add(str(related).lower())

    for item in raw.get("measures", []):
        if name := item.get("name"):
            keywords.add(str(name).lower())
            for token in str(name).split("_"):
                if len(token) > 3:
                    keywords.add(token.lower())

    for item in raw.get("golden_queries", []):
        if name := item.get("name"):
            for token in str(name).split("_"):
                if len(token) > 3:
                    keywords.add(token.lower())

    return sorted(keywords)


def _parse_dataset(file: Path, raw: dict) -> DatasetDefinition:
    """Parse bot-style or symantic-layer YAML into a dataset definition."""
    dataset_id = raw.get("id") or raw.get("table") or file.stem
    table = raw.get("table", dataset_id)
    source = raw.get("source") or f"public.{table}"
    explicit = [k.lower() for k in raw.get("keywords", [])]
    keywords = explicit or _derive_keywords(raw, dataset_id)
    description = raw.get("description", "")
    return DatasetDefinition(
        id=dataset_id,
        source=source,
        keywords=keywords,
        description=description,
        table=table,
        fields=raw.get("fields", []) or [],
        golden_queries=raw.get("golden_queries", []) or [],
    )


class SemanticCatalog:
    """Load and query dataset definitions from YAML files."""

    def __init__(self, datasets: list[DatasetDefinition]):
        self._datasets = datasets

    @classmethod
    def from_directory(cls, path: str | Path) -> SemanticCatalog:
        root = Path(path)
        datasets: list[DatasetDefinition] = []
        if not root.exists():
            return cls(datasets)
        for file in sorted(root.glob("*.yaml")):
            raw = yaml.safe_load(file.read_text()) or {}
            datasets.append(_parse_dataset(file, raw))
        return cls(datasets)

    def list_datasets(self) -> list[DatasetDefinition]:
        return list(self._datasets)
