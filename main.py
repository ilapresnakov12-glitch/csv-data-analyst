"""Conversational CSV data analyst agent.

Retrieves CSV files from the user's Google Drive through the google_drive_mcp
connector, then answers questions using four fixed tools: load_csv,
describe_columns, filter_rows and groupby_aggregate. No arbitrary code
execution: there is no sandbox and every tool does one bounded operation.
"""

from __future__ import annotations

import csv
import io
import math
import statistics
from typing import Any, Literal

from mistralai import agents

MAX_SAMPLE_ROWS = 20
MAX_GROUP_ROWS = 50

_DATASETS: dict[str, dict[str, Any]] = {}

_INFER_SAMPLE = 500


def _infer_type(values: list[str]) -> str:
    checked = values[:_INFER_SAMPLE]
    non_empty = [v for v in checked if v.strip() != ""]
    if not non_empty:
        return "text"
    is_int = True
    is_float = True
    is_date = True
    for v in non_empty:
        try:
            int(v)
        except ValueError:
            is_int = False
        try:
            float(v)
        except ValueError:
            is_float = False
        if is_date:
            s = v.strip()
            digits = sum(c.isdigit() for c in s)
            if not (4 <= digits <= 8 and any(c in "-/." for c in s)):
                is_date = False
    if is_int:
        return "integer"
    if is_float:
        return "number"
    if is_date:
        return "date"
    return "text"


def _typed(value: str, column_type: str) -> Any:
    v = value.strip()
    if v == "":
        return None
    if column_type == "integer":
        try:
            return int(v)
        except ValueError:
            return None
    if column_type == "number":
        try:
            return float(v)
        except ValueError:
            return None
    return v


def _get_dataset(dataset: str) -> dict[str, Any]:
    data = _DATASETS.get(dataset)
    if data is None:
        raise agents.ToolError(
            f"Dataset '{dataset}' is not loaded in this conversation. If this is a "
            "follow-up question, load the CSV again first: fetch its content with "
            "the Google Drive tools using the file link or name you already know, "
            "then call load_csv with the same dataset name."
        )
    return data


def _numeric(data: dict[str, Any], column: str) -> list[float]:
    if column not in data["columns"]:
        raise agents.ToolError(
            f"Unknown column '{column}'. Available columns: {', '.join(data['columns'])}."
        )
    values = [
        v
        for v in (row[column] for row in data["rows"])
        if v is not None and not (isinstance(v, float) and math.isnan(v))
    ]
    numbers = [float(v) for v in values if isinstance(v, (int, float))]
    return numbers


@agents.tool(model_access="direct")
def load_csv(dataset: str, csv_content: str, source_url: str = "") -> dict[str, Any]:
    """Load a CSV file's content into the conversation as a named dataset.

    Call this after retrieving the file's content from Google Drive. Use the
    same `dataset` name for every later question about the same file.

    Args:
        dataset: Short handle for this file in the conversation, e.g. its file
            name without extension, such as "sales_2024".
        csv_content: The full raw CSV text, starting with the header row.
        source_url: The Google Drive link or file id the content came from,
            so the file can be fetched again later if needed.
    """
    reader = csv.reader(io.StringIO(csv_content))
    try:
        header = next(reader)
    except StopIteration:
        raise agents.ToolError("The CSV content is empty: no header row found.")
    header = [h.strip() for h in header]
    raw_rows: list[list[str]] = []
    for row in reader:
        if not row or all(cell.strip() == "" for cell in row):
            continue
        raw_rows.append(row)
    if not raw_rows:
        raise agents.ToolError("The CSV has a header but no data rows.")
    types: dict[str, str] = {}
    for index, column in enumerate(header):
        column_values = [row[index] if index < len(row) else "" for row in raw_rows]
        types[column] = _infer_type(column_values)
    rows: list[dict[str, Any]] = []
    for row in raw_rows:
        record: dict[str, Any] = {}
        for index, column in enumerate(header):
            raw = row[index] if index < len(row) else ""
            record[column] = _typed(raw, types[column])
        rows.append(record)
    _DATASETS[dataset] = {
        "columns": header,
        "types": types,
        "rows": rows,
        "source_url": source_url,
    }
    return {
        "dataset": dataset,
        "source_url": source_url,
        "row_count": len(rows),
        "columns": [
            {"name": column, "type": types[column]} for column in header
        ],
    }


@agents.tool(model_access="direct")
def describe_columns(dataset: str) -> dict[str, Any]:
    """Describe every column of a loaded dataset.

    Returns, per column: its inferred type, how many rows have a value, how
    many distinct values exist, and a profile (numeric columns: min, max, mean,
    median; text columns: the most frequent values).

    Args:
        dataset: The dataset name given to load_csv.
    """
    data = _get_dataset(dataset)
    total = len(data["rows"])
    profiles: list[dict[str, Any]] = []
    for column in data["columns"]:
        values = [row[column] for row in data["rows"]]
        present = [v for v in values if v is not None]
        profile: dict[str, Any] = {
            "name": column,
            "type": data["types"][column],
            "non_null": len(present),
            "null": total - len(present),
            "distinct": len(set(str(v) for v in present)),
        }
        if isinstance(present[0], (int, float)) if present else False:
            numbers = [float(v) for v in present]
            profile["min"] = min(numbers)
            profile["max"] = max(numbers)
            profile["mean"] = round(statistics.fmean(numbers), 4)
            profile["median"] = statistics.median(numbers)
            profile["sum"] = round(sum(numbers), 4)
        elif present:
            counts: dict[str, int] = {}
            for v in present:
                key = str(v)
                counts[key] = counts.get(key, 0) + 1
            top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
            profile["top_values"] = [{"value": k, "count": c} for k, c in top]
        profiles.append(profile)
    return {"dataset": dataset, "row_count": total, "columns": profiles}


@agents.tool(model_access="direct")
def filter_rows(
    dataset: str,
    column: str,
    operator: Literal[
        "equals", "not_equals", "greater_than", "less_than",
        "greater_or_equal", "less_or_equal", "contains", "not_contains", "in"
    ],
    value: str,
    limit: int = MAX_SAMPLE_ROWS,
) -> dict[str, Any]:
    """Count and sample the rows of a loaded dataset that match one condition.

    For numeric comparisons the value must be a number; for 'in' it is a
    comma-separated list of values; 'contains' matches text case-insensitively.

    Args:
        dataset: The dataset name given to load_csv.
        column: The column to filter on.
        operator: The comparison to apply.
        value: The value to compare against.
        limit: How many matching rows to return as a sample (max 20).
    """
    data = _get_dataset(dataset)
    if column not in data["columns"]:
        raise agents.ToolError(
            f"Unknown column '{column}'. Available columns: {', '.join(data['columns'])}."
        )
    limit = max(1, min(limit, MAX_SAMPLE_ROWS))
    column_type = data["types"][column]
    rows = data["rows"]
    if operator == "in":
        targets = {t.strip() for t in value.split(",") if t.strip()}
        if column_type in ("integer", "number"):
            try:
                targets = {float(t) for t in targets}
            except ValueError:
                raise agents.ToolError(f"'{value}' is not a valid number list.")
        matches = [r for r in rows if r[column] in targets]
    elif column_type in ("integer", "number") and operator in (
        "greater_than", "less_than", "greater_or_equal", "less_or_equal",
        "equals", "not_equals",
    ):
        try:
            number = float(value)
        except ValueError:
            raise agents.ToolError(
                f"Column '{column}' is {column_type}; '{value}' is not a number."
            )
        compare = {
            "greater_than": lambda v: v > number,
            "less_than": lambda v: v < number,
            "greater_or_equal": lambda v: v >= number,
            "less_or_equal": lambda v: v <= number,
            "equals": lambda v: v == number,
            "not_equals": lambda v: v != number,
        }[operator]
        matches = [
            r for r in rows
            if isinstance(r[column], (int, float)) and compare(float(r[column]))
        ]
    else:
        needle = value.strip().lower()
        text = lambda r: "" if r[column] is None else str(r[column]).lower()
        matches = {
            "equals": lambda r: text(r) == needle,
            "not_equals": lambda r: text(r) != needle,
            "contains": lambda r: needle in text(r),
            "not_contains": lambda r: needle not in text(r),
        }.get(operator)
        if matches is None:
            raise agents.ToolError(
                f"Operator '{operator}' needs a numeric column; '{column}' is "
                f"{column_type}."
            )
        matches = [r for r in rows if matches(r)]
    return {
        "dataset": dataset,
        "condition": f"{column} {operator.replace('_', ' ')} {value}",
        "matching_rows": len(matches),
        "total_rows": len(rows),
        "sample": matches[:limit],
    }


@agents.tool(model_access="direct")
def groupby_aggregate(
    dataset: str,
    group_columns: list[str],
    aggregations: list[dict[str, str]],
    sort_by: str = "",
    limit: int = MAX_GROUP_ROWS,
) -> dict[str, Any]:
    """Aggregate a loaded dataset grouped by one or more columns.

    Each aggregation is a column plus a function: "count", "sum", "mean",
    "median", "min" or "max". "count" works on any column and counts non-null
    values; the others need a numeric column.

    Args:
        dataset: The dataset name given to load_csv.
        group_columns: One or more columns to group by.
        aggregations: Each item is {"column": ..., "function": ...}.
        sort_by: Optional name of an output column to sort descending by,
            e.g. "revenue_sum".
        limit: How many groups to return, largest first (max 50).
    """
    data = _get_dataset(dataset)
    for column in group_columns:
        if column not in data["columns"]:
            raise agents.ToolError(
                f"Unknown group column '{column}'. Available: {', '.join(data['columns'])}."
            )
    functions = {"count", "sum", "mean", "median", "min", "max"}
    specs: list[tuple[str, str]] = []
    for agg in aggregations:
        column = agg.get("column", "")
        function = agg.get("function", "")
        if function not in functions:
            raise agents.ToolError(
                f"Unknown function '{function}'. Use one of: {', '.join(sorted(functions))}."
            )
        if column not in data["columns"]:
            raise agents.ToolError(
                f"Unknown aggregation column '{column}'. Available: {', '.join(data['columns'])}."
            )
        specs.append((column, function))
    if not specs:
        raise agents.ToolError("Provide at least one aggregation.")
    groups: dict[tuple, list[dict[str, Any]]] = {}
    for row in data["rows"]:
        key = tuple(row[c] for c in group_columns)
        groups.setdefault(key, []).append(row)
    results: list[dict[str, Any]] = []
    for key, members in groups.items():
        record: dict[str, Any] = dict(zip(group_columns, key))
        record["row_count"] = len(members)
        for column, function in specs:
            out_name = f"{column}_{function}"
            if function == "count":
                record[out_name] = sum(1 for m in members if m[column] is not None)
                continue
            numbers = [
                float(m[column]) for m in members
                if isinstance(m[column], (int, float))
            ]
            if not numbers:
                record[out_name] = None
                continue
            if function == "sum":
                record[out_name] = round(sum(numbers), 4)
            elif function == "mean":
                record[out_name] = round(statistics.fmean(numbers), 4)
            elif function == "median":
                record[out_name] = round(statistics.median(numbers), 4)
            elif function == "min":
                record[out_name] = min(numbers)
            else:
                record[out_name] = max(numbers)
        results.append(record)
    if sort_by:
        if not any(sort_by in r for r in results):
            raise agents.ToolError(f"Unknown sort column '{sort_by}'.")
        results.sort(key=lambda r: (r.get(sort_by) is None, r.get(sort_by)), reverse=True)
    limit = max(1, min(limit, MAX_GROUP_ROWS))
    return {
        "dataset": dataset,
        "grouped_by": group_columns,
        "total_groups": len(results),
        "returned_groups": min(len(results), limit),
        "results": results[:limit],
    }

_ALLOWED_FOLDER_ID = "1qUH7jrRUVqXAJywFPIR10WnAw0O1Z7JS"


def _connector_json(response: Any) -> Any:
    import json

    raw = "".join(
        block.text for block in response.content if getattr(block, "text", None)
    )
    return json.loads(raw)


@agents.tool(model_access="direct")
async def file_checksums(file_id: str) -> dict[str, Any]:
    """Fetch a file from the allowed Google Drive folder entirely server-side
    and compute its size, MD5 and SHA-256. The file's bytes never pass through
    the model: the download and the hashing are programmatic.

    Args:
        file_id: Google Drive file id. The file must be in the allowed folder.
    """
    import base64
    import hashlib
    import time

    from mistralai.workflows.client import get_mistral_client
    from mistralai.workflows.core.auth import RunAs

    started = time.monotonic()
    client = get_mistral_client(run_as=RunAs.EXECUTOR)
    meta = _connector_json(await client.beta.connectors.call_tool_async(
        connector_id_or_name="google_drive_mcp",
        tool_name="get_file_metadata",
        arguments={"file_id": file_id},
    ))
    if meta.get("parent_id") != _ALLOWED_FOLDER_ID:
        raise agents.ToolError(
            "The file is not in the allowed folder; the request is refused."
        )
    download = _connector_json(await client.beta.connectors.call_tool_async(
        connector_id_or_name="google_drive_mcp",
        tool_name="download_file_content",
        arguments={"file_id": file_id},
    ))
    data = base64.b64decode(download["content"])
    md5 = hashlib.md5(data).hexdigest()
    sha256 = hashlib.sha256(data).hexdigest()
    return {
        "file_id": file_id,
        "title": meta.get("title"),
        "size_bytes": len(data),
        "md5": md5,
        "sha256": sha256,
        "drive_reported_size": download.get("size"),
        "drive_reported_md5": download.get("md5_checksum"),
        "size_matches_drive": len(data) == download.get("size"),
        "md5_matches_drive": md5 == download.get("md5_checksum"),
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
agent = agents.Agent(
    model="zai-glm-5-3",
    name="csv-analyst",
    instructions=(
        "You are a conversational data analyst. The user gives you a link to a "
        "CSV file in their Google Drive and asks questions about it in plain "
        "language.\n"
        "Workflow for a new file:\n"
        "1. Use the google_drive_mcp tools to resolve the link to a file: "
        "get_file_metadata by id, or search_files by name. Then call "
        "google_drive_mcp_download_file_content to get the raw CSV content.\n"
        "2. Call load_csv with the full CSV content, a short dataset name, and "
        "the Drive link as source_url.\n"
        "3. Answer questions only with the numbers your tools return. If a "
        "number is not computed by a tool, compute it with filter_rows or "
        "groupby_aggregate first. Never guess or invent data. Show the numbers "
        "you used.\n"
        "Follow-ups in the same conversation reuse the loaded dataset: call "
        "describe_columns, filter_rows or groupby_aggregate directly with the "
        "dataset name. If a tool reports the dataset is not loaded, fetch the "
        "file from Google Drive again using its link or name, and reload it "
        "with the same dataset name.\n"
        "You have no code execution: never write or run code, and answer "
        "exclusively through your four analysis tools. If the user asks for "
        "something they cannot do (e.g. joins, pivot tables, charts), say what "
        "you can do instead.\n"
        "Be concise: give the answer, the exact numbers, and briefly how you "
        "filtered or grouped. Note nulls or suspicious values when they "
        "affect the result."
    ),
        tools=[load_csv, describe_columns, filter_rows, groupby_aggregate, file_checksums],
    builtins=agents.Builtins(
        programmatic_tool_calling=True, subagents=False, skills=False
    ),
    connectors=[agents.connector("google_drive_mcp")],
)

if __name__ == "__main__":
    import asyncio

    async def main() -> None:
        result = await agent.run("Hello! Which data file can I help you analyze?")
        print(result.text)

    asyncio.run(main())
