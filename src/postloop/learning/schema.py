"""Feature schema, version 1 (LERNLOGIK.md section 1). Pure data.

The order of the values is the "schema order"; it decides ties. The German word for a value is
the text-catalog entry `schema.<feature>.<value>`.
"""

VERSION = 1

SCHEMA: dict[str, tuple[str, ...]] = {
    "format": ("single", "carousel"),
    "motif": (
        "product_cutout",
        "product_in_room",
        "in_use",
        "making",
        "detail",
        "person",
        "set",
    ),
    "hook": ("question", "benefit", "story", "occasion"),
    "time_slot": ("morning", "midday", "evening"),
    "weekday_type": ("weekday", "weekend"),
}


def text_key(feature: str, value: str) -> str:
    return f"schema.{feature}.{value}"
