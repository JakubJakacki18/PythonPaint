import numpy as np
import pytest
from PIL import Image, ImageDraw

from utils.enums.minutia_type import MinutiaType
from utils.fingerprint_service import (
    ExtractionParameters,
    FingerprintService,
    Minutia,
)


def draw_lines(lines, width=5, size=200) -> np.ndarray:
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    for line in lines:
        draw.line(line, fill="black", width=width)
    return np.array(image)


def counts(arr: np.ndarray, **kwargs) -> dict[MinutiaType, int]:
    parameters = ExtractionParameters(border_margin=0, **kwargs)
    features = FingerprintService.extract_features(arr, parameters)
    return {t: n for t, n in features.counts().items() if n}


class TestCrossingNumber:
    def test_crossing_number_values(self):
        skeleton = np.zeros((7, 7), dtype=bool)
        skeleton[3, 1:6] = True
        skeleton[1:3, 3] = True
        skeleton[5, 5] = True
        cn = FingerprintService.crossing_number(skeleton)

        assert cn[3, 1] == 1
        assert cn[3, 2] == 2
        assert cn[3, 3] == 3
        assert cn[5, 5] == 0
        assert cn[0, 0] == -1

    def test_crossing_point_has_cn_4(self):
        skeleton = np.zeros((5, 5), dtype=bool)
        skeleton[2, :] = True
        skeleton[:, 2] = True
        assert FingerprintService.crossing_number(skeleton)[2, 2] == 4

    def test_thinning_gives_one_pixel_wide_line(self):
        mask = np.zeros((20, 40), dtype=bool)
        mask[8:13, 5:35] = True
        skeleton = FingerprintService.thinning(mask)
        assert skeleton.any()
        assert (skeleton.sum(axis=0) <= 1).all()


class TestMinutiaeTypes:
    @pytest.mark.parametrize(
        "lines, expected",
        [
            ([[(30, 100), (170, 100)]], {MinutiaType.ENDING: 2}),
            ([[(30, 40), (170, 160)]], {MinutiaType.ENDING: 2}),
            (
                [
                    [(100, 180), (100, 100)],
                    [(100, 100), (40, 30)],
                    [(100, 100), (160, 30)],
                ],
                {MinutiaType.ENDING: 3, MinutiaType.BIFURCATION: 1},
            ),
            (
                [[(30, 60), (170, 60)], [(100, 60), (100, 170)]],
                {MinutiaType.ENDING: 3, MinutiaType.BIFURCATION: 1},
            ),
            (
                [[(30, 30), (170, 170)], [(170, 30), (30, 170)]],
                {MinutiaType.ENDING: 4, MinutiaType.CROSSING: 1},
            ),
        ],
    )
    def test_shapes(self, lines, expected):
        assert counts(draw_lines(lines)) == expected

    def test_isolated_point(self):
        image = Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(image).ellipse([45, 45, 53, 53], fill="black")
        assert counts(np.array(image)) == {MinutiaType.ISOLATED: 1}

    def test_light_ridges_on_dark_background(self):
        arr = 255 - draw_lines([[(30, 100), (170, 100)]])
        assert counts(arr, light_ridges=True) == {MinutiaType.ENDING: 2}

    def test_polarity_is_detected_automatically(self):
        arr = draw_lines([[(30, 100), (170, 100)]])
        assert counts(arr) == counts(255 - arr) == {MinutiaType.ENDING: 2}


class TestFalseMinutiaeFiltering:
    def test_close_minutiae_are_removed_in_pairs(self):
        minutiae = [
            Minutia(10, 10, MinutiaType.ENDING),
            Minutia(13, 10, MinutiaType.ENDING),
            Minutia(50, 50, MinutiaType.BIFURCATION),
        ]
        result = FingerprintService.remove_close_minutiae(minutiae, 6)
        assert result == [Minutia(50, 50, MinutiaType.BIFURCATION)]

    def test_broken_ridge_endings_are_removed(self):
        arr = draw_lines([[(30, 100), (98, 100)], [(102, 100), (170, 100)]])
        assert counts(arr, min_distance=0) == {MinutiaType.ENDING: 4}
        assert counts(arr, min_distance=12) == {MinutiaType.ENDING: 2}

    def test_border_endings_are_ignored(self):
        arr = draw_lines([[(0, 60), (200, 60)], [(0, 100), (200, 100)]])
        features = FingerprintService.extract_features(arr, ExtractionParameters())
        assert features.minutiae == []

    def test_synthetic_fingerprint_singularities(self):
        h = w = 400
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        phase = 2 * np.pi * xx / 10
        singularities = [(120, 120), (280, 150), (200, 300)]
        for sx, sy in singularities:
            phase += np.arctan2(yy - sy, xx - sx)
        pattern = (np.cos(phase) > 0).astype(np.uint8) * 255
        arr = np.stack([pattern] * 3, axis=-1)
        outside = ((yy - 200) / 190) ** 2 + ((xx - 200) / 170) ** 2 > 1
        arr[outside] = 255

        features = FingerprintService.extract_features(arr, ExtractionParameters())

        assert len(features.minutiae) == len(singularities)
        for sx, sy in singularities:
            assert any(
                abs(m.x - sx) <= 4 and abs(m.y - sy) <= 4 for m in features.minutiae
            )
