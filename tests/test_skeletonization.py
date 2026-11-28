import time
import unittest

import numpy as np
from scipy.ndimage import label, generate_binary_structure

from utils.skeletonization import Skeletonization

ALGORITHMS = (Skeletonization.kmm, Skeletonization.k3m)


def _components(binary: np.ndarray) -> int:
    return label(binary, structure=generate_binary_structure(2, 2))[1]


def _sample_image(size: int = 1000) -> np.ndarray:
    yy, xx = np.mgrid[:size, :size]
    image = np.zeros((size, size), dtype=np.uint8)
    image[(yy - size * 0.3) ** 2 + (xx - size * 0.3) ** 2 < (size * 0.2) ** 2] = 1
    image[size // 2 : size // 2 + size // 10, size // 10 : size - size // 10] = 1
    image[size // 10 : size - size // 10, size * 7 // 10 : size * 7 // 10 + 40] = 1
    ring = (yy - size * 0.75) ** 2 + (xx - size * 0.3) ** 2
    image[(ring < (size * 0.15) ** 2) & (ring > (size * 0.08) ** 2)] = 1
    return image


class TestSkeletonization(unittest.TestCase):
    def test_preserves_connectivity(self):
        image = _sample_image(400)
        for algorithm in ALGORITHMS:
            skeleton = algorithm(image)
            self.assertEqual(_components(image), _components(skeleton))
            self.assertTrue(np.all(skeleton <= image))

    def test_skeleton_is_thin(self):
        image = _sample_image(400)
        for algorithm in ALGORITHMS:
            skeleton = algorithm(image)
            self.assertLess(skeleton.sum(), image.sum() * 0.05)

    def test_line_is_unchanged(self):
        image = np.zeros((20, 20), dtype=np.uint8)
        image[10, 2:18] = 1
        for algorithm in ALGORITHMS:
            np.testing.assert_array_equal(algorithm(image), image)

    def test_empty_and_full_image(self):
        for algorithm in ALGORITHMS:
            self.assertEqual(algorithm(np.zeros((10, 10))).sum(), 0)
            self.assertGreater(algorithm(np.ones((10, 10))).sum(), 0)

    def test_is_fast(self):
        image = _sample_image(1000)
        for algorithm in ALGORITHMS:
            start = time.perf_counter()
            algorithm(image)
            self.assertLess(time.perf_counter() - start, 1.0)


if __name__ == "__main__":
    unittest.main()
