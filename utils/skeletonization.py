import numpy as np

# Wagi sąsiadów (KMM i K3M):
#   128   1   2
#    64   P   4
#    32  16   8
_NEIGHBOURS = (
    (-1, 0, 1),
    (-1, 1, 2),
    (0, 1, 4),
    (1, 1, 8),
    (1, 0, 16),
    (1, -1, 32),
    (0, -1, 64),
    (-1, -1, 128),
)


def _lookup(values) -> np.ndarray:
    table = np.zeros(256, dtype=bool)
    table[list(values)] = True
    return table


def _sticking_runs(lengths) -> list[int]:
    return [
        sum(1 << ((start + i) % 8) for i in range(length))
        for length in lengths
        for start in range(8)
    ]


# KMM
_KMM_FOURS = _lookup(_sticking_runs((2, 3, 4)))
_KMM_DELETION = _lookup(
    [
        3, 5, 7, 12, 13, 14, 15, 20, 21, 22, 23, 28, 29, 30, 31, 48, 52, 53, 54,
        55, 56, 60, 61, 62, 63, 65, 67, 69, 71, 77, 79, 80, 81, 83, 84, 85, 86,
        87, 88, 89, 91, 92, 93, 94, 95, 97, 99, 101, 103, 109, 111, 112, 113,
        115, 116, 117, 118, 119, 120, 121, 123, 124, 125, 126, 127, 131, 133,
        135, 141, 143, 149, 151, 157, 159, 181, 183, 189, 191, 192, 193, 195,
        197, 199, 205, 207, 208, 209, 211, 212, 213, 214, 215, 216, 217, 219,
        220, 221, 222, 223, 224, 225, 227, 229, 231, 237, 239, 240, 241, 243,
        244, 245, 246, 247, 248, 249, 251, 252, 253, 254, 255,
    ]
)  # fmt: skip

# K3M
_K3M_A0 = _lookup(
    [
        3, 6, 7, 12, 14, 15, 24, 28, 30, 31, 48, 56, 60, 62, 63, 96, 112, 120,
        124, 126, 127, 129, 131, 135, 143, 159, 191, 192, 193, 195, 199, 207,
        224, 225, 227, 231, 239, 240, 241, 243, 247, 248, 249, 251, 252, 253,
        254,
    ]
)  # fmt: skip
_K3M_PHASES = (
    _lookup(_sticking_runs((3,))),
    _lookup(_sticking_runs((3, 4))),
    _lookup(_sticking_runs((3, 4, 5))),
    _lookup(_sticking_runs((3, 4, 5, 6))),
    _lookup(
        [
            7, 14, 15, 28, 30, 31, 56, 60, 62, 63, 112, 120, 124, 126, 131, 135,
            143, 159, 191, 193, 195, 199, 207, 224, 225, 227, 231, 239, 240, 241,
            243, 248, 249, 251, 252, 254,
        ]
    ),
)  # fmt: skip
_K3M_A1PIX = _K3M_A0


class _BinaryGrid:
    """
    Obraz binarny z ramką tła o szerokości 1 px, przechowywany jako płaska tablica.

    Algorytmy KMM i K3M usuwają piksele sekwencyjnie - decyzja dla piksela zależy
    od pikseli usuniętych wcześniej. Piksele o tej samej parzystości (y % 2, x % 2)
    nie są 8-sąsiadami, więc w obrębie jednej takiej podsiatki usunięcia nie wpływają
    na siebie i można je wykonać wektorowo. Przetwarzanie czterech podsiatek po kolei
    jest więc równoważne przetwarzaniu sekwencyjnemu (w innej kolejności niż
    rastrowa), a koszt jest proporcjonalny do liczby pikseli konturu.
    """

    def __init__(self, binary: np.ndarray):
        h, w = binary.shape
        self.shape = (h, w)
        self.stride = w + 2
        padded = np.zeros((h + 2, w + 2), dtype=np.uint8)
        padded[1:-1, 1:-1] = binary != 0
        self.pixels = padded.ravel()
        self.offsets = np.array(
            [dy * self.stride + dx for dy, dx, _ in _NEIGHBOURS], dtype=np.intp
        )
        self.weights = np.array([wt for _, _, wt in _NEIGHBOURS], dtype=np.int32)
        self._stamp = np.empty(self.pixels.size, dtype=np.int32)

    def to_array(self) -> np.ndarray:
        h, w = self.shape
        return self.pixels.reshape(h + 2, w + 2)[1:-1, 1:-1].copy()

    def object_indices(self) -> np.ndarray:
        return np.flatnonzero(self.pixels)

    def contour_indices(self) -> np.ndarray:
        """Piksele obiektu posiadające co najmniej jednego sąsiada tła (8-sąsiedztwo)."""
        h, w = self.shape
        padded = self.pixels.reshape(h + 2, w + 2)
        interior = padded[1:-1, 1:-1].astype(bool)
        for dy, dx, _ in _NEIGHBOURS:
            interior &= padded[1 + dy : h + 1 + dy, 1 + dx : w + 1 + dx] != 0
        contour = np.zeros_like(padded, dtype=bool)
        contour[1:-1, 1:-1] = (padded[1:-1, 1:-1] != 0) & ~interior
        return np.flatnonzero(contour)

    def neighbour_weights(self, idx: np.ndarray) -> np.ndarray:
        return self.pixels[idx[:, None] + self.offsets].astype(np.int32) @ self.weights

    def has_edge_background(self, idx: np.ndarray) -> np.ndarray:
        """Czy piksel styka się z tłem bokiem (4-sąsiedztwo)."""
        edge_offsets = self.offsets[[0, 2, 4, 6]]
        return self.pixels[idx[:, None] + edge_offsets].min(axis=1) == 0

    def delete_sequentially(self, idx: np.ndarray, table: np.ndarray) -> np.ndarray:
        """
        Usuwa piksele z `idx`, których waga sąsiedztwa (liczona na bieżąco) należy
        do `table`. Zwraca indeksy usuniętych pikseli.
        """
        if idx.size == 0:
            return idx
        idx = idx[self.pixels[idx] != 0]
        rows, cols = np.divmod(idx, self.stride)
        parity = (rows & 1) * 2 + (cols & 1)
        deleted = []
        for p in range(4):
            candidates = idx[parity == p]
            if candidates.size == 0:
                continue
            to_delete = candidates[table[self.neighbour_weights(candidates)]]
            self.pixels[to_delete] = 0
            deleted.append(to_delete)
        if not deleted:
            return idx[:0]
        return np.concatenate(deleted)

    def updated_contour(self, contour: np.ndarray, deleted: np.ndarray) -> np.ndarray:
        """
        Kontur po usunięciu pikseli - nowym konturem mogą stać się tylko sąsiedzi
        usuniętych pikseli, więc nie trzeba przeglądać całego obrazu.
        """
        candidates = np.concatenate(
            (contour, (deleted[:, None] + self.offsets).ravel())
        )
        candidates = candidates[self.pixels[candidates] != 0]
        positions = np.arange(candidates.size, dtype=np.int32)
        self._stamp[candidates] = positions
        return candidates[self._stamp[candidates] == positions]


class Skeletonization:
    @staticmethod
    def kmm(binary: np.ndarray) -> np.ndarray:
        """
        Szkieletyzacja algorytmem KMM (Saeed, Rybnik, Tabędzki).

        :param binary: tablica 2D, wartości niezerowe oznaczają obiekt
        :return: tablica 2D uint8 (1 - szkielet, 0 - tło)
        """
        grid = _BinaryGrid(binary)
        contour = grid.contour_indices()

        while contour.size:
            # Oznaczenie 2 (styk z tłem bokiem) i 3 (styk z tłem tylko rogiem)
            edge = grid.has_edge_background(contour)
            # Oznaczenie 4 - piksele konturu z 2, 3 lub 4 sklejonymi sąsiadami
            fours_mask = _KMM_FOURS[grid.neighbour_weights(contour)]
            fours = contour[fours_mask]
            twos = contour[edge & ~fours_mask]
            threes = contour[~edge & ~fours_mask]

            # Usunięcie czwórek (sprawdzane na bieżąco, aby nie rozspójnić obiektu)
            deleted = [grid.delete_sequentially(fours, _KMM_FOURS)]
            # Usuwanie dwójek, potem trójek według tablicy usuwania
            for marked in (twos, threes):
                deleted.append(grid.delete_sequentially(marked, _KMM_DELETION))

            deleted = np.concatenate(deleted)
            if deleted.size == 0:
                break
            contour = grid.updated_contour(contour, deleted)

        return grid.to_array()

    @staticmethod
    def k3m(binary: np.ndarray) -> np.ndarray:
        """
        Szkieletyzacja algorytmem K3M (Saeed, Tabędzki, Rybnik, Adamski).

        :param binary: tablica 2D, wartości niezerowe oznaczają obiekt
        :return: tablica 2D uint8 (1 - szkielet, 0 - tło)
        """
        grid = _BinaryGrid(binary)
        contour = grid.contour_indices()

        while contour.size:
            # Faza 0 - oznaczenie brzegu
            border = contour[_K3M_A0[grid.neighbour_weights(contour)]]

            # Fazy 1-5 - usuwanie pikseli brzegu o 3, 3-4, ..., 3-7 sklejonych sąsiadach
            deleted = []
            for table in _K3M_PHASES:
                removed = grid.delete_sequentially(border, table)
                if removed.size:
                    deleted.append(removed)
                    border = border[grid.pixels[border] != 0]

            # Faza 6 - odznaczenie brzegu (brzeg jest wyznaczany od nowa)
            if not deleted:
                break
            contour = grid.updated_contour(contour, np.concatenate(deleted))

        # Ścienianie szkieletu do szerokości jednego piksela
        grid.delete_sequentially(grid.object_indices(), _K3M_A1PIX)
        return grid.to_array()
