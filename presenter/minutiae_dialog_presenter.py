import os
from typing import Optional

import numpy as np
from PIL import Image as PILImage
from PyQt6.QtGui import QImage, QPainter

from model.image import Image
from utils.fingerprint_service import FingerprintFeatures, FingerprintService
from utils.image_service import ImageService
from view.minutia_marker import draw_marker
from view.minutiae_dialog import MinutiaeDialog


class MinutiaeDialogPresenter:
    IMAGE_SLOTS = 2

    def __init__(self, model: Optional[Image], view: Optional[MinutiaeDialog]):
        self.view = view
        self.images: list[np.ndarray | None] = [None] * self.IMAGE_SLOTS
        self.features: list[FingerprintFeatures | None] = [None] * self.IMAGE_SLOTS
        self.has_canvas_image = isinstance(model, Image)
        if self.has_canvas_image:
            image = model.image.convertToFormat(QImage.Format.Format_RGB888)
            self.images[0], _, _ = ImageService.load_image_to_arr(image)

    def init_images(self):
        if self.has_canvas_image:
            self.view.set_image_name(0, "Zaznaczony obraz z płótna")
        self.recalculate()

    def load_image(self, index: int, filename: str):
        try:
            self.images[index] = np.array(PILImage.open(filename).convert("RGB"))
        except OSError as error:
            self.view.show_error(f"Nie udało się wczytać obrazu:\n{error}")
            return
        self.view.set_image_name(index, os.path.basename(filename))
        self.recalculate(index)

    def recalculate(self, index: Optional[int] = None):
        parameters = self.view.get_parameters()
        indices = range(self.IMAGE_SLOTS) if index is None else (index,)
        for i in indices:
            if self.images[i] is not None:
                self.features[i] = FingerprintService.extract_features(
                    self.images[i], parameters
                )
        self.redraw()

    def redraw(self):
        show_skeleton = self.view.is_skeleton_shown()
        for i, (arr, features) in enumerate(zip(self.images, self.features)):
            if arr is not None and features is not None:
                self.view.set_image(i, self.render(arr, features, show_skeleton))
        self.view.set_counts([f.counts() if f else None for f in self.features])

    @staticmethod
    def render(
        arr: np.ndarray, features: FingerprintFeatures, show_skeleton: bool
    ) -> QImage:
        if show_skeleton:
            gray = np.full(features.skeleton.shape, 255, dtype=np.uint8)
            gray[features.ridges] = 215
            gray[features.skeleton] = 0
            base = ImageService.convert_to_3d_array(gray)
        else:
            base = np.ascontiguousarray(arr)
        height, width = base.shape[:2]
        image = QImage(
            base.data, width, height, 3 * width, QImage.Format.Format_RGB888
        ).copy()

        radius = max(4.0, min(width, height) / 70)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for minutia in features.minutiae:
            draw_marker(painter, minutia.type, minutia.x + 0.5, minutia.y + 0.5, radius)
        painter.end()
        return image
