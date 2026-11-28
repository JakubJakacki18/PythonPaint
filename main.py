import os
import sys


def _is_ide_polluted_path(path: str) -> bool:
    markers = (
        "mount_Cursor",
        "/Cursor-",
        "cursor/resources",
        "JetBrains",
        "jbr/",
        "pycharm",
        "PyCharm",
        ".mount_",
    )
    appdir = os.environ.get("APPDIR", "")
    if appdir and appdir in path:
        return True
    lower = path.lower()
    return any(marker.lower() in lower for marker in markers)


def _strip_polluted_paths(value: str) -> str | None:
    parts = [p for p in value.split(":") if p and not _is_ide_polluted_path(p)]
    return ":".join(parts) if parts else None


def _clean_ide_qt_env() -> None:
    for var in (
        "QT_PLUGIN_PATH",
        "QT_QPA_PLATFORM_PLUGIN_PATH",
        "QML2_IMPORT_PATH",
        "QML_IMPORT_PATH",
    ):
        os.environ.pop(var, None)

    for var in ("LD_LIBRARY_PATH", "GSETTINGS_SCHEMA_DIR", "PERLLIB", "XDG_DATA_DIRS"):
        raw = os.environ.get(var)
        if not raw:
            continue
        cleaned = _strip_polluted_paths(raw)
        if cleaned:
            os.environ[var] = cleaned
        else:
            os.environ.pop(var, None)


_clean_ide_qt_env()
# Dialog kolorów używa legacy OpenGL (glBegin/glOrtho) — GLES RHI to psuje.
os.environ.setdefault("QT_OPENGL", "desktop")

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QSurfaceFormat
from PyQt6.QtWidgets import QApplication

from utils.container import Container


def main():
    # Musi być PRZED QApplication — bez tego 2. QOpenGLWidget/2. start pada na RHI.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL)

    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    fmt.setVersion(2, 1)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    print(f"[PythonPaint] Qt platform={app.platformName()}", flush=True)

    container = Container()
    presenter = container.presenter()
    view = container.view()
    presenter.view = view
    view.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
