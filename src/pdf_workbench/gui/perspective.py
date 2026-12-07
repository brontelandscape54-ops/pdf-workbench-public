from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QInputDevice, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QFileDialog, QGraphicsEllipseItem, QGraphicsItem,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget)

from pdf_workbench.core.perspective import correct_perspective, load_image, save_jpeg, save_png


def _pixmap(im: Image.Image) -> QPixmap:
    fmt, channels = {
        "RGB": (QImage.Format.Format_RGB888, 3),
        "RGBA": (QImage.Format.Format_RGBA8888, 4),
        "L": (QImage.Format.Format_Grayscale8, 1),
    }[im.mode]
    data = im.tobytes()
    return QPixmap.fromImage(QImage(data, im.width, im.height, im.width * channels, fmt).copy())


class _View(QGraphicsView):
    """Zoom under the cursor. Space+drag pans without moving selection points."""

    def __init__(self, parent=None, *, preview_navigation=False):
        super().__init__(parent)
        self._auto_fit = True
        self._preview_navigation = preview_navigation
        self._base_drag_mode = (QGraphicsView.DragMode.ScrollHandDrag
                                if preview_navigation else QGraphicsView.DragMode.NoDrag)
        self.setDragMode(self._base_drag_mode)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def fit_image(self):
        scene = self.scene()
        if scene is not None and not scene.sceneRect().isEmpty():
            self.fitInView(scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            self._auto_fit = True

    def zoom_by(self, factor: float):
        if self.scene() is None or self.scene().sceneRect().isEmpty():
            return
        current = self.transform().m11()
        next_scale = current * factor
        if not (0.02 <= next_scale <= 16):
            return
        self._auto_fit = False
        self.scale(factor, factor)

    def actual_size(self):
        current = self.transform().m11()
        if current > 0:
            self.zoom_by(1.0 / current)

    def _pan_pixels(self, dx: float, dy: float) -> None:
        # QWheelEvent's delta describes content scrolling.
        hbar, vbar = self.horizontalScrollBar(), self.verticalScrollBar()
        hbar.setValue(hbar.value() - round(dx))
        vbar.setValue(vbar.value() - round(dy))

    def wheelEvent(self, event):
        if self._preview_navigation:
            pixel_delta = event.pixelDelta()
            device = event.device()
            trackpad = (device is not None and
                        device.type() == QInputDevice.DeviceType.TouchPad)
            if not pixel_delta.isNull() or trackpad:
                if not pixel_delta.isNull():
                    self._pan_pixels(pixel_delta.x(), pixel_delta.y())
                else:
                    angle = event.angleDelta()
                    self._pan_pixels(angle.x() / 3, angle.y() / 3)
                event.accept()
                return
        delta = event.angleDelta().y()
        if delta:
            self.zoom_by(1.25 if delta > 0 else 0.8)
            event.accept()
            return
        super().wheelEvent(event)

    def _native_pinch(self, delta: float) -> None:
        """Qt macOS ZoomNativeGesture values are incremental, not absolute."""
        self.zoom_by(max(0.1, 1.0 + delta))

    def viewportEvent(self, event):
        # On macOS a pinch is a native Zoom gesture, not a two-finger scroll.
        if (event.type() == QEvent.Type.NativeGesture and
                event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):
            self._native_pinch(event.value())
            event.accept()
            return True
        return super().viewportEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.setDragMode(self._base_drag_mode)
            event.accept()
            return
        super().keyReleaseEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._auto_fit:
            self.fit_image()


class _Handle(QGraphicsEllipseItem):
    def __init__(self, width, height, changed):
        super().__init__(-11, -11, 22, 22)
        self.width, self.height, self.changed = width, height, changed
        self.setZValue(10)
        self.setBrush(QColor("#f8d255"))
        self.setPen(QPen(QColor("#173a50"), 2))
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
                      QGraphicsItem.GraphicsItemFlag.ItemIsFocusable |
                      QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges |
                      QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("ドラッグ、または矢印キーで1ピクセル移動（Shiftで10ピクセル）")

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            return QPointF(min(max(value.x(), 0), self.width - 1),
                           min(max(value.y(), 0), self.height - 1))
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.changed()
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        self.setFocus()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)
        self.changed()

    def mouseReleaseEvent(self, event):
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        vectors = {
            Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
            Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1),
        }
        direction = vectors.get(event.key())
        if direction is not None:
            step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            self.setPos(self.pos() + QPointF(direction[0] * step, direction[1] * step))
            event.accept()
            return
        super().keyPressEvent(event)


class _PreviewDialog(QDialog):
    """Separate, modeless result viewer. Does not write or modify the source."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("台形補正プレビュー — PDF Workbench")
        self.resize(1000, 750)
        self.scene = QGraphicsScene(self)
        self.view = _View(self, preview_navigation=True)
        self.view.setScene(self.scene)
        root = QVBoxLayout(self)
        controls = QHBoxLayout()
        for caption, callback in (
            ("＋", lambda _checked=False: self.view.zoom_by(1.6)),
            ("－", lambda _checked=False: self.view.zoom_by(1 / 1.6)),
            ("100%", self.view.actual_size),
            ("全体表示", self.view.fit_image),
        ):
            button = QPushButton(caption)
            button.clicked.connect(callback)
            controls.addWidget(button)
        root.addLayout(controls)
        self.note = QLabel("「補正プレビュー」を押すと結果を表示します。")
        root.addWidget(self.note)
        root.addWidget(self.view, 1)

    def set_result(self, image: Image.Image) -> None:
        pixmap = _pixmap(image)
        self.scene.clear()
        self.scene.addPixmap(pixmap)
        self.scene.setSceneRect(0, 0, image.width, image.height)
        self.view.fit_image()
        self.note.setText(
            f"補正結果：{image.width} × {image.height} px。"
            "表示の拡大・縮小は保存画像に影響しません。"
        )

    def mark_stale(self) -> None:
        self.note.setText(
            "四隅の位置が変更されました。メイン画面の「補正プレビュー」で再計算してください。"
        )


class PerspectiveDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("画像の台形補正 — PDF Workbench")
        self.resize(1200, 780)
        self.path = None
        self.image = None
        self.handles = []
        self.lines = []
        self.setting_up = False
        self.active_corner = 0
        self.preview_window: _PreviewDialog | None = None

        root = QVBoxLayout(self)
        buttons = QHBoxLayout()
        for caption, callback in (
            ("画像を開く…", self.open_image),
            ("補正プレビュー（別ウィンドウ）", self.preview),
            ("画像を保存（PNG / JPEG）…", self.save_image),
        ):
            button = QPushButton(caption)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        root.addLayout(buttons)

        self.input_scene = QGraphicsScene(self)
        self.input_view = _View(self)
        self.input_view.setScene(self.input_scene)

        main_area = QHBoxLayout()
        left_panel = QWidget(self)
        left_layout = QVBoxLayout(left_panel)
        left_layout.addWidget(QLabel("元画像：黄色の四隅をドラッグして補正"))
        zoom_buttons = QHBoxLayout()
        for caption, callback in (
            ("＋", lambda _checked=False: self.input_view.zoom_by(1.6)),
            ("－", lambda _checked=False: self.input_view.zoom_by(1 / 1.6)),
            ("100%", self.input_view.actual_size),
            ("全体表示", self.input_view.fit_image),
        ):
            button = QPushButton(caption)
            button.clicked.connect(callback)
            zoom_buttons.addWidget(button)
        left_layout.addLayout(zoom_buttons)
        left_layout.addWidget(self.input_view, 1)
        main_area.addWidget(left_panel, 1)

        sidebar = QWidget(self)
        sidebar.setFixedWidth(280)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.addWidget(QLabel("選択した四隅の拡大表示（約4.5倍）"))
        self.loupe = QLabel("画像を開くと四隅の拡大画像を表示します")
        self.loupe.setFixedSize(200, 200)
        self.loupe.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loupe.setStyleSheet("border: 1px solid #666;")
        sidebar_layout.addWidget(self.loupe)
        self.corner_coordinates = QLabel("選択点：なし")
        self.corner_coordinates.setWordWrap(True)
        sidebar_layout.addWidget(self.corner_coordinates)
        hints = QLabel(
            "黄色の点をクリック → 矢印キーで1pxずつ移動。\n"
            "Shift＋矢印キーで10px。\n"
            "ホイールで拡大／縮小。\n"
            "Spaceキー＋ドラッグで表示位置を移動。"
        )
        hints.setWordWrap(True)
        sidebar_layout.addWidget(hints)
        sidebar_layout.addStretch(1)
        main_area.addWidget(sidebar)
        root.addLayout(main_area, 1)

        help_label = QLabel(
            "四隅の内側だけを補正します。双線形補間・自動色補正なし。"
            "標準はPNG可逆保存。JPEGは非可逆圧縮で確認後に保存します。"
            "ICCプロファイルは引き継ぎ、EXIFは保存しません。元画像は上書きしません."
        )
        help_label.setWordWrap(True)
        root.addWidget(help_label)

    def open_image(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "画像を開く", "", "画像 (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)"
        )
        if not filename:
            return
        try:
            im = load_image(filename)
            pixmap = _pixmap(im)
        except Exception as exc:
            QMessageBox.critical(self, "読み込みに失敗", str(exc))
            return
        self.path, self.image = Path(filename), im
        self.setting_up = True
        self.input_scene.clear()
        self.handles, self.lines = [], []
        if self.preview_window is not None:
            self.preview_window.scene.clear()
            self.preview_window.note.setText(
                "別の画像を開きました。「補正プレビュー」で再計算してください。"
            )
        self.input_scene.addPixmap(pixmap)
        margin = 0.03 * max(im.width, im.height)
        self.input_scene.setSceneRect(
            -margin, -margin, im.width + 2 * margin, im.height + 2 * margin
        )
        for _ in range(4):
            pen = QPen(QColor("#00b5e5"), 2)
            pen.setCosmetic(True)
            line = self.input_scene.addLine(0, 0, 0, 0, pen)
            line.setZValue(5)
            self.lines.append(line)
        for x, y in (
            (0, 0), (im.width - 1, 0),
            (im.width - 1, im.height - 1), (0, im.height - 1),
        ):
            index = len(self.handles)
            handle = _Handle(im.width, im.height, lambda i=index: self._changed(i))
            self.input_scene.addItem(handle)
            self.handles.append(handle)
            handle.setPos(x, y)
        self.setting_up = False
        self._update_lines()
        self.input_view.fit_image()
        self._show_loupe(0)

    def _changed(self, index: int):
        if self.setting_up:
            return
        self.active_corner = index
        self._update_lines()
        self._show_loupe(index)
        if self.preview_window is not None:
            self.preview_window.mark_stale()

    def _show_loupe(self, index: int):
        if self.image is None or len(self.handles) != 4:
            return
        position = self.handles[index].pos()
        x, y = round(position.x()), round(position.y())
        self.corner_coordinates.setText(
            f"{('左上', '右上', '右下', '左下')[index]}："
            f" x={position.x():.1f}, y={position.y():.1f}\n"
            f"原画像 {self.image.width} × {self.image.height} px"
        )
        radius = 24
        cropped = self.image.crop((x-radius, y-radius, x+radius+1, y+radius+1))
        pix = _pixmap(cropped).scaled(
            200, 200, Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        painter = QPainter(pix)
        painter.setPen(QPen(QColor("#00eeff"), 2))
        c = 100
        for x1, y1, x2, y2 in (
            (c, 0, c, c-7), (c, c+7, c, 199),
            (0, c, c-7, c), (c+7, c, 199, c),
        ):
            painter.drawLine(x1, y1, x2, y2)
        painter.end()
        self.loupe.setPixmap(pix)

    def _update_lines(self):
        if len(self.handles) != 4:
            return
        for i, line in enumerate(self.lines):
            a, b = self.handles[i].pos(), self.handles[(i + 1) % 4].pos()
            line.setLine(a.x(), a.y(), b.x(), b.y())

    def _correct(self):
        if self.image is None:
            raise ValueError("画像を開いてください")
        points = tuple((p.pos().x(), p.pos().y()) for p in self.handles)
        return correct_perspective(self.image, points)

    def preview(self):
        try:
            result = self._correct()
            if self.preview_window is None:
                self.preview_window = _PreviewDialog(self)
            self.preview_window.set_result(result)
            self.preview_window.show()
            self.preview_window.raise_()
            self.preview_window.activateWindow()
        except Exception as exc:
            QMessageBox.warning(self, "補正できません", str(exc))

    def save_image(self):
        if self.path is None or self.image is None:
            QMessageBox.information(self, "画像の台形補正", "画像を開いてください")
            return
        suggested = self.path.with_name(self.path.stem + "_perspective.png")
        filename, selected_filter = QFileDialog.getSaveFileName(
            self, "画像を保存", str(suggested),
            "PNG（可逆圧縮・推奨） (*.png);;JPEG（非可逆圧縮・画質95） (*.jpg *.jpeg)",
            "PNG（可逆圧縮・推奨） (*.png)",
        )
        if not filename:
            return
        jpeg = selected_filter.startswith("JPEG")
        output = Path(filename)
        if jpeg:
            if output.suffix.lower() not in {".jpg", ".jpeg"}:
                output = output.with_suffix(".jpg")
        elif output.suffix.lower() != ".png":
            output = output.with_suffix(".png")
        if output.resolve() == self.path.resolve():
            QMessageBox.warning(self, "上書き禁止", "元画像は上書きできません")
            return
        if jpeg:
            if self.image.mode == "RGBA":
                QMessageBox.warning(
                    self, "JPEG保存不可",
                    "透明度を保持できないため、この画像はPNGで保存してください。",
                )
                return
            response = QMessageBox.question(
                self, "JPEG保存の確認",
                "JPEGは非可逆圧縮のため、透視変換とは別に画素値が変わります。\n"
                "画質95・色差サブサンプリングなしで保存します。続けますか？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if response != QMessageBox.StandardButton.Yes:
                return
        try:
            result = self._correct()
            icc = self.image.info.get("icc_profile")
            if jpeg:
                save_jpeg(result, output, icc)
            else:
                save_png(result, output, icc)
        except Exception as exc:
            QMessageBox.critical(self, "保存できません", str(exc))
            return
        QMessageBox.information(self, "保存しました", str(output))


def install_perspective(window):
    file_menu = window.menuBar().actions()[0].menu()
    action = file_menu.addAction("画像の台形補正…")
    def launch():
        dialog = PerspectiveDialog(window)
        dialog.exec()
    action.triggered.connect(launch)
