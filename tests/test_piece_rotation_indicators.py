"""Rotation markers in PDF Workbench editor and page thumbnails."""
from __future__ import annotations

import fitz
import pytest
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsSimpleTextItem

from pdf_workbench.core.models import (
    CustomSplitDirection, CustomSplitNode, PageSplitSettings, SplitMode,
    custom_node_at_path,
)
from pdf_workbench.gui.page_view import PageView, _CustomRegionItem
from pdf_workbench.gui.workbench_window import WorkbenchMainWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance()
    if instance is None:
        instance = QApplication([])
    yield instance


def settings() -> PageSplitSettings:
    return PageSplitSettings(
        mode=SplitMode.CUSTOM,
        custom_root=CustomSplitNode(
            direction=CustomSplitDirection.VERTICAL,
            first=CustomSplitNode(rotation_degrees=90),
            second=CustomSplitNode(rotation_degrees=0),
        ),
        custom_order=[(0,), (1,)],
    )


def _region(view: PageView, path):
    return next(item for item in view._custom_items
                if isinstance(item, _CustomRegionItem) and item.path == path)


def _markers(view: PageView):
    return [item.text() for item in view._custom_items
            if isinstance(item, QGraphicsSimpleTextItem) and "↻" in item.text()]


def test_preview_rotated_region_is_amber_when_not_selected(app):
    view = PageView()
    try:
        view.set_page(QPixmap(400, 240), settings())
        assert view.select_custom_path((1,))  # select the non-rotated piece
        marked = _region(view, (0,))
        assert marked.pen().color().red() > marked.pen().color().blue()
        assert marked.brush().color().alpha() == 48
        assert _markers(view) == ["↻90°"]
        # Selected non-rotated regions still use their existing blue styling.
        selected = _region(view, (1,))
        assert selected.pen().color().blue() > selected.pen().color().red()
    finally:
        view.close()


def test_selected_rotated_region_keeps_blue_selection_and_angle(app):
    view = PageView()
    try:
        view.set_page(QPixmap(400, 240), settings())
        assert view.select_custom_path((0,))
        selected = _region(view, (0,))
        assert selected.pen().color().blue() > selected.pen().color().red()
        assert "↻90°" in _markers(view)
        # Editing the setting should immediately rebuild the mark.
        custom_node_at_path(view._settings.custom_root, (0,)).rotation_degrees = 0
        view.set_settings(view._settings)
        assert _markers(view) == []
    finally:
        view.close()


def test_thumbnail_marks_only_rotated_region(app):
    window = WorkbenchMainWindow()
    window.doc = fitz.open()
    window.doc.new_page(width=360, height=240)
    window.page_settings = [settings()]
    try:
        thumbnail = window._render_thumbnail(0)
        pixels = thumbnail.toImage()
        # The unrotated left region remains white; right is softly amber.
        unrotated = pixels.pixelColor(15, 53)
        rotated = pixels.pixelColor(105, 53)
        assert unrotated.green() >= 248
        assert rotated.green() < unrotated.green()
        assert rotated.blue() < unrotated.blue()
        custom_node_at_path(window.page_settings[0].custom_root, (0,)).rotation_degrees = 0
        plain_pixels = window._render_thumbnail(0).toImage()
        plain = plain_pixels.pixelColor(105, 53)
        assert plain.green() >= 248
    finally:
        window.close()
