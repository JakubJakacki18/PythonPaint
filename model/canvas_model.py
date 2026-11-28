from PyQt6.QtGui import QColor, QImage, QPainter

from model.point import Point
from model.shape import Shape
from utils.flood_fill import build_composite, fill_image


class CanvasModel:
    def __init__(self):
        self.background: QImage | None = None
        self.shapes = []

    def ensure_background(self, width: int, height: int) -> QImage:
        width = max(1, int(width))
        height = max(1, int(height))

        if (
            self.background is not None
            and self.background.width() == width
            and self.background.height() == height
        ):
            return self.background

        new_background = QImage(width, height, QImage.Format.Format_RGB32)
        new_background.fill(QColor("white"))

        if self.background is not None:
            painter = QPainter(new_background)
            painter.drawImage(0, 0, self.background)
            painter.end()

        self.background = new_background
        if self.background is None:
            raise Exception("Background is None")
        return self.background

    def fill_background(
        self,
        x: int,
        y: int,
        color: tuple[int, int, int],
        *,
        is_global: bool = False,
        tolerance: int = 0,
        max_pixels: int | None = None,
    ) -> None:
        if self.background is None:
            return
        visible = build_composite(self.background, self.shapes)
        fill_image(
            self.background,
            x,
            y,
            color,
            visible=visible,
            is_global=is_global,
            tolerance=tolerance,
            max_pixels=max_pixels,
        )

    def add_shape(self, shape: Shape):
        self.shapes.append(shape)

    def remove_shape(self, shape: Shape):
        if shape in self.shapes:
            self.shapes.remove(shape)

    def clear_selection(self):
        for s in self.shapes:
            s.selected = False

    def shape_at(self, p: Point):
        for s in reversed(self.shapes):
            if s.contains(p):
                return s
        return None
