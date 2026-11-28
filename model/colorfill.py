from dataclasses import dataclass


@dataclass(frozen=True)
class ColorFill:
    toleration : int
    pixel_count : int
    is_global : bool