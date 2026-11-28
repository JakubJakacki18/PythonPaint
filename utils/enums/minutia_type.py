from enum import Enum


class MinutiaType(Enum):
    ISOLATED = 0
    ENDING = 1
    BIFURCATION = 3
    CROSSING = 4

    @staticmethod
    def from_crossing_number(crossing_number: int) -> "MinutiaType | None":
        if crossing_number == 0:
            return MinutiaType.ISOLATED
        if crossing_number == 1:
            return MinutiaType.ENDING
        if crossing_number == 3:
            return MinutiaType.BIFURCATION
        if crossing_number >= 4:
            return MinutiaType.CROSSING
        return None
