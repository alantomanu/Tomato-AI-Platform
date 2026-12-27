"""Common type aliases used across the platform."""

from typing import Any

# JSON type aliases for type-safe JSON handling
JSONPrimitive = str | int | float | bool | None
JSONDict = dict[str, Any]
JSONList = list[Any]
JSON = JSONPrimitive | JSONDict | JSONList
