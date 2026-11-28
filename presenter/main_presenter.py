import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QWidget

from model.bezier_curve import BezierCurve
from model.color_model import ColorModel
from model.image import Image
from model.polygon import Polygon
from utils.commands import (
    InvokerQueue,
    ImportCommand,
    ExportCommand,
    AsyncLoopThread,
    OpenFileCommand,
)
from utils.pnm_importer import PnmFormat
from view.bezier_canvas_widget import BezierCanvasWidget
from view.bezier_curve_dialog import BezierCurveDialog
from view.binary_dialog import BinaryDialog
from view.filter_dialog import FilterDialog
from view.histogram_dialog import HistogramDialog
from view.minutiae_dialog import MinutiaeDialog
from view.morph_dialog import MorphDialog
from view.pixel_analysis_dialog import PixelAnalysisDialog
from view.polygon_canvas_widget import PolygonCanvasWidget
from view.rgb_transformation_dialog import RgbTransformationDialog
from view.skeleton_dialog import SkeletonDialog
from .bezier_curve_dialog_presenter import BezierCurveDialogPresenter
from .binarization_dialog_presenter import BinarizationDialogPresenter
from .color_picker_dialog_presenter import ColorPickerDialogPresenter
from view.color_dialog import ColorDialog
from view.main_window import View
from model.canvas_model import CanvasModel
from model.pen import Pen
from model.point import Point
from utils.enums.tools import Tools
from .filter_dialog_presenter import FilterDialogPresenter
from .histogram_dialog_presenter import HistogramDialogPresenter
from .minutiae_dialog_presenter import MinutiaeDialogPresenter
from .morph_dialog_presenter import MorphDialogPresenter
from .pixel_analysis_presenter import PixelAnalysisPresenter
from .rgb_transformation_dialog_presenter import RgbTransformationDialogPresenter
from .skeleton_dialog_presenter import SkeletonDialogPresenter


class Presenter:
    def __init__(self, model: CanvasModel, view: View | None, shape_factories):
        self.model = model
        self.view = view
        self.tool = Tools.NONE
        self.shape_factories = shape_factories
        self.current_pen = Pen()
        self.width = 2
        self.drawing_shape = None
        self.start_pos = None
        self.dragging = False
        self.selected_shape = None
        self.last_mouse_pos = None
        self.command_queue = InvokerQueue()
        self.loop = AsyncLoopThread()

    def set_tool(self, tool: Tools):
        self.tool = tool
        self.drawing_shape = None
        self.model.clear_selection()
        self.selected_shape = None
        self.view.refresh()

    def handle_mouse_press(self, clicked_point: Point):
        self.start_pos = clicked_point
        if self.tool in self.shape_factories:
            factory = self.shape_factories[self.tool]
            self.drawing_shape = factory(self.current_pen, clicked_point)
            self.model.add_shape(self.drawing_shape)
            self.view.refresh()
            return
        match self.tool:
            case Tools.FILL:
                self._fill_background(clicked_point)
            case Tools.MOVE | Tools.SCALE:
                self.model.clear_selection()
                shape = self.model.shape_at(clicked_point)
                if shape:
                    self.view.toggle_photo_edit_options_enabled(False)
                    shape.selected = True
                    self.selected_shape = shape
                    self.dragging = True
                    self.last_mouse_pos = clicked_point
                else:
                    self.view.toggle_photo_edit_options_enabled(False)
                    self.selected_shape = None
            case Tools.SELECT:
                shape = self.model.shape_at(clicked_point)
                if shape:
                    shape.selected = True
                    self.selected_shape = shape
                    self.view.toggle_photo_edit_options_enabled(
                        isinstance(shape, Image)
                    )
                else:
                    self.selected_shape = None
                    self.view.toggle_photo_edit_options_enabled(False)
            case Tools.NONE | _:
                print(f"Selected tool: {self.tool}")
                return
        self.view.refresh()

    def handle_mouse_release(self):
        if self.tool == Tools.SELECT:
            return
        if self.tool != Tools.TEXT:
            self.drawing_shape = None
        self.start_pos = None
        self.dragging = False
        self.selected_shape = None
        self.view.refresh()

    def handle_mouse_move(self, current_point: Point):
        if self.drawing_shape is not None and self.tool != Tools.TEXT:
            if self.tool == Tools.FREE_DRAW:
                self.drawing_shape.add_point(current_point)
            else:
                self.drawing_shape.resize_by(current_point)
        if self.selected_shape is not None and self.dragging:
            if self.tool == Tools.MOVE:
                translation_vector = Point(
                    current_point.x - self.last_mouse_pos.x,
                    current_point.y - self.last_mouse_pos.y,
                )
                self.selected_shape.move_by(translation_vector)
            elif self.tool == Tools.SCALE:
                self.selected_shape.resize_by(current_point)
            else:
                raise Exception("Operation is forbidden")
            self.last_mouse_pos = current_point
        self.view.refresh()

    def handle_key_press(self, event):
        if self.drawing_shape is not None and self.tool == Tools.TEXT:
            if event.key() == Qt.Key.Key_Backspace:
                self.drawing_shape.delete_last_character()
            elif event.text().isprintable():
                self.drawing_shape.set_text(event.text())
        self.view.refresh()

    def get_shapes(self):
        return self.model.shapes

    def ensure_background(self, width: int, height: int):
        return self.model.ensure_background(width, height)

    def _fill_background(self, clicked_point: Point):
        canvas = self.view.canvasPlaceholder
        self.model.ensure_background(canvas.width(), canvas.height())
        tolerance, max_pixels, is_global = self.view.get_color_fill_model()
        self.model.fill_background(
            int(clicked_point.x),
            int(clicked_point.y),
            self.current_pen.color,
            is_global=is_global,
            tolerance=tolerance,
            max_pixels=max_pixels,
        )

    def save_canvas(self, filename: str):
        self.view.save_pixmap(filename)

    def close(self):
        # Wcześniej pass — proces żył, a 2. Run z PyCharma padał na QRhiGles2.
        from PyQt6.QtWidgets import QApplication

        if self.view is not None:
            self.view.close()
        qapp = QApplication.instance()
        if qapp is not None:
            qapp.quit()

    def open(self):
        pass

    def set_color(self):
        dialog_presenter = ColorPickerDialogPresenter(
            ColorModel(*self.current_pen.color), None
        )
        dialog = ColorDialog(dialog_presenter, parent=self.view)
        dialog_presenter.view = dialog
        dialog.update_from_rgb()
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                color = dialog_presenter.model
                self.current_pen = Pen((color.r, color.g, color.b), self.width)
                self.view.set_color_button(color.r, color.g, color.b)
        finally:
            dialog.shutdown_gl()
            dialog.deleteLater()

    def filter_image(self):
        filter_presenter = FilterDialogPresenter(self.selected_shape, None)
        dialog = FilterDialog(filter_presenter)
        filter_presenter.view = dialog
        filter_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def rgb_transformation_image(self):
        rgb_transformation_presenter = RgbTransformationDialogPresenter(
            self.selected_shape, None
        )
        dialog = RgbTransformationDialog(rgb_transformation_presenter)
        rgb_transformation_presenter.view = dialog
        rgb_transformation_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def binarize_image(self):
        binarization_presenter = BinarizationDialogPresenter(self.selected_shape, None)
        dialog = BinaryDialog(binarization_presenter)
        binarization_presenter.view = dialog
        binarization_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def histogram_image(self):
        histogram_presenter = HistogramDialogPresenter(self.selected_shape, None)
        dialog = HistogramDialog(histogram_presenter)
        histogram_presenter.view = dialog
        histogram_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def morph_image(self):
        morph_presenter = MorphDialogPresenter(self.selected_shape, None)

        dialog = MorphDialog(morph_presenter)
        morph_presenter.view = dialog
        morph_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def skeletonize_image(self):
        skeleton_presenter = SkeletonDialogPresenter(self.selected_shape, None)
        dialog = SkeletonDialog(skeleton_presenter)
        skeleton_presenter.view = dialog
        skeleton_presenter.init_images()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def pixel_analysis_image(self):
        pixel_analysis_presenter = PixelAnalysisPresenter(self.selected_shape, None)
        dialog = PixelAnalysisDialog(pixel_analysis_presenter)
        pixel_analysis_presenter.view = dialog
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def minutiae_image(self):
        minutiae_presenter = MinutiaeDialogPresenter(self.selected_shape, None)
        dialog = MinutiaeDialog(minutiae_presenter)
        minutiae_presenter.view = dialog
        dialog.exec()

    def draw_polygon(self):
        self.draw_advanced_shape(PolygonCanvasWidget)

    def draw_bezier_curve(self):
        self.draw_advanced_shape(BezierCanvasWidget)

    def draw_advanced_shape(self, canvas_widget):
        bezier_curve = BezierCurve(self.current_pen)
        bezier_curve_presenter = BezierCurveDialogPresenter(bezier_curve, None)
        dialog = BezierCurveDialog(bezier_curve_presenter, canvas_widget)
        bezier_curve_presenter.view = dialog
        if dialog.exec() == QDialog.DialogCode.Accepted:
            pass

    def export_file(self, filename, selected_filter):
        if not filename:
            return
        base, ext = os.path.splitext(filename)
        selected_filter_lower = selected_filter.lower()

        if "pbm" in selected_filter_lower:
            new_ext = ".pbm"
        elif "ppm" in selected_filter_lower:
            new_ext = ".ppm"
        elif "pgm" in selected_filter_lower:
            new_ext = ".pgm"
        else:
            raise ValueError("Filter was not recognized")

        if not ext:
            ext = new_ext
            filename += ext
        elif new_ext != ext:
            raise ValueError("File extension does not match")

        if "text" in selected_filter_lower:
            mode = "text"
        elif "binary" in selected_filter_lower:
            mode = "binary"
        else:
            raise ValueError("Nie przekazano trybu exportu")
        mode_function = lambda p_text, p_binary: p_text if mode == "text" else p_binary
        match ext:
            case ".pbm":
                algorithm = mode_function(PnmFormat.PBM_TEXT, PnmFormat.PBM_BINARY)
            case ".ppm":
                algorithm = mode_function(PnmFormat.PPM_TEXT, PnmFormat.PPM_BINARY)
            case ".pgm":
                algorithm = mode_function(PnmFormat.PGM_TEXT, PnmFormat.PGM_BINARY)
            case _:
                raise ValueError("File extension does not match")
        arr, max_value = self.view.get_extracted_data_from_pixmap()

        self.loop.run_coroutine(
            self.command_queue.add_command(
                ExportCommand(filename, algorithm, arr, max_value)
            )
        )

    def open_file(self, filename: str):
        if not filename:
            return
        self.loop.run_coroutine(
            self.command_queue.add_command(OpenFileCommand(filename, self))
        )

    def import_file(self, filename: str):
        if not filename:
            return
        self.loop.run_coroutine(
            self.command_queue.add_command(ImportCommand(filename, self))
        )

    def add_image(self, image):
        image = Image(self.current_pen, Point(0, 0), None, image)
        self.model.add_shape(image)
        self.view.refresh()
