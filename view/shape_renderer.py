from collections import deque

from PyQt6.QtCore import Qt, QPointF, QRectF, QPoint
from PyQt6.QtGui import QPen, QColor, QPainter, QPolygonF, QPainterPath, QFont, QImage

from model.colorfill import ColorFill
from model.ellipse import Ellipse
from model.free_draw import FreeDraw
from model.image import Image
from model.line import Line
from model.pen import Pen
from model.rectangle import Rectangle
from model.text import Text
from model.triangle import Triangle
from utils.point_converter import PointConverter


class ShapeRenderer:
    @staticmethod
    def draw_text(painter: QPainter,pen:Pen,text:Text):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        font = QFont("Arial", 14)
        painter.setFont(font)
        painter.setPen(qt_pen)
        painter.drawText(PointConverter.convert_point_to_qpoint_f(text.p1,)[0],text.text)
        # painter.drawText(QRectF(text.p1.x,
        #                  text.p1.y,
        #                  text.p2.x-text.p1.x,
        #                  text.p2.y-text.p1.y),Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,text.text)

    @staticmethod
    def draw_rectangle(painter : QPainter, pen:Pen, rect:Rectangle):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        painter.setPen(qt_pen)
        painter.drawRect(int(rect.p1.x),
                         int(rect.p1.y),
                         int(rect.p2.x-rect.p1.x),
                         int(rect.p2.y-rect.p1.y))

    @staticmethod
    def draw_ellipse(painter : QPainter, pen:Pen, ellipse: Ellipse):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        painter.setPen(qt_pen)
        painter.drawEllipse(int(ellipse.p1.x),
                         int(ellipse.p1.y),
                         int(ellipse.p2.x - ellipse.p1.x),
                         int(ellipse.p2.y - ellipse.p1.y))
    @staticmethod
    def draw_triangle(painter : QPainter, pen:Pen, triangle: Triangle):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        painter.setPen(qt_pen)
        a_vertex,b_vertex,c_vertex = triangle.get_vertex()
        polygon = QPolygonF([
            QPointF(int(a_vertex.x),int(a_vertex.y)),
            QPointF(int(b_vertex.x),int(b_vertex.y)),
            QPointF(int(c_vertex.x),int(c_vertex.y)),
        ])
        painter.drawPolygon(polygon)

    @staticmethod
    def draw_line(painter : QPainter, pen:Pen, line: Line):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        painter.setPen(qt_pen)
        # print("Line: ",int(line.p1.x),int(line.p1.y),int(line.p2.x - line.p1.x),int(line.p2.y - line.p1.y))
        painter.drawLine(QPointF(int(line.p1.x),int(line.p1.y)),
                         QPointF(int(line.p2.x),int(line.p2.y)))

    @staticmethod
    def draw_free(painter:QPainter, pen:Pen, free_draw : FreeDraw):
        qt_pen = ShapeRenderer.initialize_pen(pen)
        painter.setPen(qt_pen)
        path = QPainterPath()
        q_points = PointConverter.convert_point_to_qpoint_f(*free_draw.points_list)
        if q_points:
            # print(type(q_points[0]))
            path.moveTo(q_points[0])
            for q_point in q_points[1:]:
                path.lineTo(q_point)
        painter.drawPath(path)

    @staticmethod
    def initialize_pen(pen:Pen) -> QPen:
        q_color = QColor(*pen.color)
        qt_pen = QPen(q_color,pen.width,
                      Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin)
        return qt_pen

    @staticmethod
    def draw_image(painter: QPainter, pen:Pen, image:Image):
        painter.drawImage(QPoint(int(image.p1.x), int(image.p1.y)),image.image)

    @staticmethod
    def fill_color(painter: QPainter, pen, color_fill: ColorFill):
        image = painter.device()

        if not isinstance(image, QImage):
            raise TypeError("QPainter musi rysować bezpośrednio na QImage.")

        q_color = QColor(*pen.color)
        x, y = pen.x, pen.y

        if not (0 <= x < image.width() and 0 <= y < image.height()):
            return

        background_color = image.pixelColor(x, y)

        if q_color == background_color:
            return

        if pen.options.get("is_global"):
            # Zamień wszystkie piksele o kolorze tła.
            for py in range(image.height()):
                for px in range(image.width()):
                    if image.pixelColor(px, py) == background_color:
                        image.setPixelColor(px, py, q_color)
        else:
            # Flood fill: zamień połączony obszar tego samego koloru.
            queue = deque([(x, y)])
            visited = set()

            while queue:
                px, py = queue.popleft()

                if (px, py) in visited:
                    continue

                visited.add((px, py))

                if not (0 <= px < image.width() and 0 <= py < image.height()):
                    continue

                if image.pixelColor(px, py) != background_color:
                    continue

                image.setPixelColor(px, py, q_color)

                queue.append((px + 1, py))
                queue.append((px - 1, py))
                queue.append((px, py + 1))
                queue.append((px, py - 1))

        painter.drawImage(0, 0, image)
