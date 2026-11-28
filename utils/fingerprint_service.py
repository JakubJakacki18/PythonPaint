from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import (
    binary_dilation,
    binary_erosion,
    binary_fill_holes,
    generate_binary_structure,
    label,
    uniform_filter,
)

from utils.enums.binary_operation import BinaryOperation
from utils.enums.minutia_type import MinutiaType
from utils.image_service import ImageService


@dataclass
class ExtractionParameters:
    binarization: BinaryOperation = BinaryOperation.OTSU
    # None — polaryzacja wykrywana automatycznie dla każdego obrazu
    light_ridges: bool | None = None
    min_distance: int = 8
    spur_length: int = 8
    border_margin: int = 10
    min_component_size: int = 30


@dataclass(frozen=True)
class Minutia:
    x: int
    y: int
    type: MinutiaType


@dataclass
class FingerprintFeatures:
    ridges: np.ndarray
    skeleton: np.ndarray
    minutiae: list[Minutia] = field(default_factory=list)

    def counts(self) -> dict[MinutiaType, int]:
        result = {minutia_type: 0 for minutia_type in MinutiaType}
        for minutia in self.minutiae:
            result[minutia.type] += 1
        return result


class FingerprintService:
    # Sąsiedzi P1..P8 zgodnie z ruchem wskazówek zegara, zaczynając od góry:
    # P8 P1 P2
    # P7 P  P3
    # P6 P5 P4
    NEIGHBOUR_OFFSETS = (
        (-1, 0),
        (-1, 1),
        (0, 1),
        (1, 1),
        (1, 0),
        (1, -1),
        (0, -1),
        (-1, -1),
    )

    @staticmethod
    def extract_features(
        arr: np.ndarray, parameters: ExtractionParameters | None = None
    ) -> FingerprintFeatures:
        parameters = parameters or ExtractionParameters()
        ridges = FingerprintService.binarize(arr, parameters)
        skeleton = FingerprintService.thinning(ridges)
        skeleton = FingerprintService.prune_spurs(skeleton, parameters.spur_length)
        crossing_numbers = FingerprintService.crossing_number(skeleton)
        minutiae = FingerprintService.detect_minutiae(skeleton, crossing_numbers)

        roi = FingerprintService.region_of_interest(ridges, parameters.border_margin)
        minutiae = [m for m in minutiae if roi[m.y, m.x]]
        minutiae = FingerprintService.remove_close_minutiae(
            minutiae, parameters.min_distance
        )
        return FingerprintFeatures(ridges, skeleton, minutiae)

    @staticmethod
    def binarize(arr: np.ndarray, parameters: ExtractionParameters) -> np.ndarray:
        """Zwraca maskę bool, w której True oznacza linię papilarną."""
        gray = ImageService.grayscale_of_image(arr)
        if parameters.binarization == BinaryOperation.SAUVOLA:
            gray_3d = ImageService.convert_to_3d_array(gray)
            bright = ImageService.sauvola_binarization(gray_3d) > 0
        else:
            bright = gray > ImageService.otsu_threshold(gray)

        light_ridges = parameters.light_ridges
        if light_ridges is None:
            light_ridges = FingerprintService.has_light_ridges(bright)
        ridges = bright if light_ridges else ~bright
        return FingerprintService._remove_small_regions(
            ridges, parameters.min_component_size
        )

    @staticmethod
    def has_light_ridges(bright: np.ndarray) -> bool:
        """Tło odcisku dominuje przy krawędziach obrazu — jeśli są one
        w większości ciemne, linie papilarne są jasne."""
        border = np.concatenate(
            (bright[0, :], bright[-1, :], bright[1:-1, 0], bright[1:-1, -1])
        )
        return border.mean() < 0.5

    @staticmethod
    def _remove_small_regions(mask: np.ndarray, min_size: int) -> np.ndarray:
        if min_size <= 1:
            return mask
        struct = generate_binary_structure(rank=2, connectivity=2)
        result = mask.copy()
        # Najpierw usuwamy drobne plamki szumu, potem zalewamy drobne dziury,
        # które po szkieletyzacji dawałyby fałszywe pary rozwidleń.
        for target in (True, False):
            labeled, count = label(result == target, structure=struct)
            if count == 0:
                continue
            sizes = np.bincount(labeled.ravel())
            small = sizes < min_size
            small[0] = False
            result[small[labeled]] = not target
        return result

    @staticmethod
    def thinning(mask: np.ndarray) -> np.ndarray:
        """Szkieletyzacja Guo-Hall (wariant Lam-Lee-Suen).

        W przeciwieństwie do Zhang-Suen nie zostawia "schodków" połączonych
        4-spójnie, przy których Crossing Number nie wykrywa rozgałęzień.
        """
        img = np.pad(mask.astype(np.uint8), 1)
        while True:
            changed = False
            for step in (0, 1):
                center = img[1:-1, 1:-1]
                # x1..x8 — sąsiedzi od wschodu, przeciwnie do ruchu wskazówek zegara
                x1 = img[1:-1, 2:]
                x2 = img[:-2, 2:]
                x3 = img[:-2, 1:-1]
                x4 = img[:-2, :-2]
                x5 = img[1:-1, :-2]
                x6 = img[2:, :-2]
                x7 = img[2:, 1:-1]
                x8 = img[2:, 2:]
                x = (x1, x2, x3, x4, x5, x6, x7, x8, x1)

                hilditch_cn = sum(
                    (x[2 * i] == 0) & ((x[2 * i + 1] == 1) | (x[2 * i + 2] == 1))
                    for i in range(4)
                )
                n1 = sum(x[2 * i] | x[2 * i + 1] for i in range(4))
                n2 = sum(x[2 * i + 1] | x[2 * i + 2] for i in range(4))
                n = np.minimum(n1, n2)
                if step == 0:
                    g3 = ((x2 | x3 | (1 - x8)) & x1) == 0
                else:
                    g3 = ((x6 | x7 | (1 - x4)) & x5) == 0

                to_remove = (
                    (center == 1) & (hilditch_cn == 1) & (n >= 2) & (n <= 3) & g3
                )
                if to_remove.any():
                    center[to_remove] = 0
                    changed = True
            if not changed:
                break
        return img[1:-1, 1:-1].astype(bool)

    @staticmethod
    def prune_spurs(skeleton: np.ndarray, max_length: int) -> np.ndarray:
        """Usuwa krótkie odgałęzienia szkieletu (artefakty szkieletyzacji
        na końcach i krawędziach linii), które dają fałszywe pary
        zakończenie + rozwidlenie."""
        if max_length <= 0:
            return skeleton
        result = skeleton.copy()
        h, w = result.shape

        def ring(y: int, x: int) -> list[bool]:
            return [
                0 <= y + dy < h and 0 <= x + dx < w and bool(result[y + dy, x + dx])
                for dy, dx in FingerprintService.NEIGHBOUR_OFFSETS
            ]

        def neighbours(y: int, x: int) -> list[tuple[int, int]]:
            return [
                (y + dy, x + dx)
                for (dy, dx), present in zip(
                    FingerprintService.NEIGHBOUR_OFFSETS, ring(y, x)
                )
                if present
            ]

        def local_crossing_number(y: int, x: int) -> int:
            values = ring(y, x)
            return sum(values[i] != values[(i + 1) % 8] for i in range(8)) // 2

        endings = np.argwhere(FingerprintService.crossing_number(result) == 1)
        for y, x in endings:
            if not result[y, x]:
                continue
            path = [(int(y), int(x))]
            visited = set(path)
            while len(path) <= max_length:
                candidates = [p for p in neighbours(*path[-1]) if p not in visited]
                if any(local_crossing_number(*p) >= 3 for p in candidates):
                    for py, px in path:
                        result[py, px] = False
                    break
                if not candidates:
                    break
                path.append(candidates[0])
                visited.update(candidates)
        return result

    @staticmethod
    def crossing_number(skeleton: np.ndarray) -> np.ndarray:
        """CN = 1/2 * sum(|P_i - P_(i+1)|) dla i = 1..8, gdzie P9 = P1.

        Dla pikseli tła zwracana jest wartość -1.
        """
        padded = np.pad(skeleton.astype(np.int8), 1)
        h, w = skeleton.shape
        neighbours = [
            padded[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]
            for dy, dx in FingerprintService.NEIGHBOUR_OFFSETS
        ]
        total = np.zeros((h, w), dtype=np.int16)
        for i in range(8):
            total += np.abs(neighbours[i] - neighbours[(i + 1) % 8])
        crossing_numbers = total // 2
        crossing_numbers[~skeleton] = -1
        return crossing_numbers

    @staticmethod
    def detect_minutiae(
        skeleton: np.ndarray, crossing_numbers: np.ndarray
    ) -> list[Minutia]:
        minutiae: list[Minutia] = []

        for cn_value, minutia_type in (
            (0, MinutiaType.ISOLATED),
            (1, MinutiaType.ENDING),
        ):
            ys, xs = np.nonzero(crossing_numbers == cn_value)
            minutiae.extend(
                Minutia(int(x), int(y), minutia_type) for y, x in zip(ys, xs)
            )

        # Rozgałęzienie po szkieletyzacji często daje kilka sąsiadujących pikseli
        # z CN >= 3 — scalamy je w jedną minucję. Skrzyżowanie dwóch linii
        # objawia się albo pikselem z CN >= 4, albo parą bliskich rozwidleń.
        branch_points = crossing_numbers >= 3
        if not branch_points.any():
            return minutiae
        struct = generate_binary_structure(rank=2, connectivity=2)
        clusters, count = label(
            binary_dilation(branch_points, structure=struct), structure=struct
        )
        ys, xs = np.nonzero(branch_points)
        ids = clusters[ys, xs]
        sizes = np.bincount(ids, minlength=count + 1)
        mean_x = np.bincount(ids, weights=xs, minlength=count + 1)
        mean_y = np.bincount(ids, weights=ys, minlength=count + 1)
        max_cn = np.zeros(count + 1, dtype=np.int16)
        np.maximum.at(max_cn, ids, crossing_numbers[ys, xs])

        for cluster_id in np.nonzero(sizes)[0]:
            size = sizes[cluster_id]
            is_crossing = max_cn[cluster_id] >= 4 or size >= 2
            minutiae.append(
                Minutia(
                    int(round(mean_x[cluster_id] / size)),
                    int(round(mean_y[cluster_id] / size)),
                    MinutiaType.CROSSING if is_crossing else MinutiaType.BIFURCATION,
                )
            )
        return minutiae

    @staticmethod
    def region_of_interest(ridges: np.ndarray, border_margin: int) -> np.ndarray:
        """Obszar odcisku — pomija tło i pas przy krawędzi, gdzie linie
        papilarne urywają się, tworząc fałszywe zakończenia."""
        block = max(8, min(ridges.shape) // 16)
        density = uniform_filter(ridges.astype(np.float32), size=block)
        roi = binary_fill_holes(density > 0.1)
        # Uśrednianie rozlewa maskę o ~pół bloku poza ostatnią linię papilarną.
        erosion = block // 2 + border_margin if border_margin > 0 else 0
        if erosion > 0:
            roi = binary_erosion(roi, iterations=erosion, border_value=0)
        return roi

    @staticmethod
    def remove_close_minutiae(
        minutiae: list[Minutia], min_distance: int
    ) -> list[Minutia]:
        """Usuwa obie minucje z każdej pary bliższej niż min_distance
        (przerwane linie, krótkie odgałęzienia, mostki)."""
        if min_distance <= 0 or len(minutiae) < 2:
            return minutiae
        points = np.array([(m.x, m.y) for m in minutiae], dtype=np.float32)
        diff = points[:, None, :] - points[None, :, :]
        distances = np.hypot(diff[..., 0], diff[..., 1])
        np.fill_diagonal(distances, np.inf)
        too_close = (distances < min_distance).any(axis=1)
        return [m for m, remove in zip(minutiae, too_close) if not remove]
