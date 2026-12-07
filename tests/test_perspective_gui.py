"""Regression checks for perspective corner controls at photo-scale zoom."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent
from PIL import Image
from PySide6.QtWidgets import QApplication, QGraphicsItem, QGraphicsScene, QGraphicsView

from pdf_workbench.gui.perspective import PerspectiveDialog, _Handle, _PreviewDialog, _View


def _app():
    return QApplication.instance() or QApplication([])


def test_handle_keeps_device_pixel_size_and_can_be_hit_at_image_corner():
    app = _app()
    view = _View()
    view.resize(560, 430)
    scene = QGraphicsScene()
    view.setScene(scene)
    scene.setSceneRect(-130, -130, 4260, 3260)
    handle = _Handle(4000, 3000, lambda: None)
    scene.addItem(handle)
    handle.setPos(0, 0)
    view.show()
    app.processEvents()
    view.fitInView(scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    pixel_rect = handle.deviceTransform(view.viewportTransform()).mapRect(handle.boundingRect())
    assert pixel_rect.width() >= 20
    assert scene.itemAt(QPointF(0, 0), view.viewportTransform()) is handle
    assert handle.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsMovable
    view.close()


def test_input_drag_does_not_pan_scene():
    app = _app()
    dialog = PerspectiveDialog()
    assert dialog.input_view.dragMode() == QGraphicsView.DragMode.NoDrag
    dialog.close()


def test_zoom_and_fit_change_only_view_transform():
    app = _app()
    view = _View()
    view.resize(650, 500)
    scene = QGraphicsScene()
    view.setScene(scene)
    scene.setSceneRect(0, 0, 4000, 3000)
    view.show()
    app.processEvents()
    view.fit_image()
    initial = view.transform().m11()
    view.zoom_by(2)
    assert view.transform().m11() > initial
    assert view._auto_fit is False
    view.fit_image()
    assert abs(view.transform().m11() - initial) < 0.001
    view.close()


def test_keyboard_moves_handle_by_one_source_pixel():
    app = _app()
    scene = QGraphicsScene()
    handle = _Handle(500, 400, lambda: None)
    scene.addItem(handle)
    handle.setPos(50, 60)
    handle.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right,
                                   Qt.KeyboardModifier.NoModifier))
    assert handle.pos() == QPointF(51, 60)
    handle.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down,
                                   Qt.KeyboardModifier.ShiftModifier))
    assert handle.pos() == QPointF(51, 70)


def test_main_layout_gives_input_image_its_own_full_height_panel():
    app = _app()
    dialog = PerspectiveDialog()
    dialog.show()
    app.processEvents()
    # The loupe is in a right-hand sidebar, not below the editable image.
    root = dialog.layout()
    main_area = root.itemAt(1).layout()
    left_widget = main_area.itemAt(0).widget()
    sidebar_widget = main_area.itemAt(1).widget()
    assert dialog.input_view.parentWidget() is left_widget
    assert dialog.loupe.parentWidget() is sidebar_widget
    assert dialog.input_view.height() > 250
    dialog.close()


def test_preview_is_a_separate_view_and_marks_outdated_result():
    app = _app()
    parent = PerspectiveDialog()
    child = _PreviewDialog(parent)
    child.set_result(Image.new("RGB", (48, 32), "white"))
    assert child.scene.sceneRect().width() == 48
    assert child.scene.sceneRect().height() == 32
    assert "補正結果" in child.note.text()
    child.mark_stale()
    assert "再計算" in child.note.text()
    child.close()
    parent.close()


def test_preview_supports_mouse_drag_and_native_pinch():
    app = _app()
    view = _View(preview_navigation=True)
    scene = QGraphicsScene()
    view.setScene(scene)
    view.resize(550, 400)
    scene.setSceneRect(0, 0, 3200, 2400)
    view.show()
    app.processEvents()
    view.fit_image()
    assert view.dragMode() == QGraphicsView.DragMode.ScrollHandDrag
    initial = view.transform().m11()
    view._native_pinch(0.25)
    assert view.transform().m11() > initial
    view.close()


def test_preview_touchpad_pan_changes_scrollbar_not_image():
    app = _app()
    view = _View(preview_navigation=True)
    scene = QGraphicsScene()
    view.setScene(scene)
    view.resize(420, 330)
    scene.setSceneRect(0, 0, 1800, 1500)
    view.show()
    app.processEvents()
    view.fit_image()
    view.zoom_by(4)
    scrollbar = view.verticalScrollBar()
    scrollbar.setValue((scrollbar.minimum() + scrollbar.maximum()) // 2)
    before = scrollbar.value()
    scene_before = scene.sceneRect()
    view._pan_pixels(0, 45)
    assert scrollbar.value() < before
    assert scene.sceneRect() == scene_before
    view.close()
