from PyQt6 import QtGui
from PyQt6.QtCore import Qt, QRect

from utils.draw_map import DRAW_MAP
from view.base_canvas_widget import BaseCanvasWidget


class CanvasWidget(BaseCanvasWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        if not self.presenter:
            painter.fillRect(self.rect(), QtGui.QColor("white"))
            return

        background = self.presenter.ensure_background(self.width(), self.height())
        painter.drawImage(0, 0, background)

        for shape in self.presenter.get_shapes():
            render_func = DRAW_MAP.get(type(shape))
            if render_func is None:
                continue
            render_func(painter, shape.pen, shape)

        if self.presenter.selected_shape:
            painter.setPen(QtGui.QPen(Qt.GlobalColor.blue, 1, Qt.PenStyle.DashLine))
            x1, y1, x2, y2 = self.presenter.selected_shape.bounding_box()
            painter.drawRect(
                QRect(int(x1), int(y1), int(x2 - x1), int(y2 - y1))
            )
