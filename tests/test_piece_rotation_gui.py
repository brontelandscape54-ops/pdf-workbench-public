"""Qt controls for selecting and undoing per-piece OCR rotation."""
from __future__ import annotations

import fitz
import pytest
from PySide6.QtWidgets import QApplication

from pdf_workbench.core.models import (
    CustomSplitDirection, PageSplitSettings, SplitMode,
    custom_node_at_path, split_custom_leaf,
)
from pdf_workbench.gui.workbench_window import WorkbenchMainWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance()
    if instance is None:
        instance = QApplication([])
    return instance


@pytest.fixture
def window(app):
    result = WorkbenchMainWindow()
    result.doc = fitz.open()
    result.doc.new_page(width=320, height=220)
    settings = PageSplitSettings(mode=SplitMode.CUSTOM)
    split_custom_leaf(settings.custom_root, (), CustomSplitDirection.VERTICAL)
    settings.custom_order = [(0,), (1,)]
    result.page_settings = [settings]
    result.current_page = 0
    result.page_list.addItem("1")
    result._show_current_page()
    yield result
    result.close()


def angle(window, path):
    return custom_node_at_path(window.page_settings[0].custom_root, path).rotation_degrees


def test_one_piece_rotation_is_absolute_and_undoable(window):
    assert window.page_view.select_custom_path((0,))
    combo = window.custom_rotation_combo
    assert combo.isEnabled()
    assert combo.currentData() == 0

    combo.setCurrentIndex(combo.findData(90))
    assert angle(window, (0,)) == 90
    assert angle(window, (1,)) == 0
    assert len(window._undo_stack) == 1
    window.undo()
    assert angle(window, (0,)) == 0
    assert angle(window, (1,)) == 0
    window.redo()
    assert angle(window, (0,)) == 90
    assert angle(window, (1,)) == 0


def test_multi_piece_rotation_and_mixed_display(window):
    combo = window.custom_rotation_combo
    assert window.page_view.select_custom_path((0,))
    combo.setCurrentIndex(combo.findData(90))
    window.page_view.restore_custom_selection({(0,), (1,)}, (0,))
    window._refresh_custom_selection_label()
    assert combo.currentIndex() == -1
    assert combo.isEnabled()
    before = len(window._undo_stack)

    combo.setCurrentIndex(combo.findData(180))
    assert angle(window, (0,)) == 180
    assert angle(window, (1,)) == 180
    assert len(window._undo_stack) == before + 1
    window.undo()
    assert angle(window, (0,)) == 90
    assert angle(window, (1,)) == 0


def test_reorder_mode_disables_rotation(window):
    window.page_view.restore_custom_selection({(0,), (1,)}, (0,))
    window.start_custom_reorder()
    assert window.page_view.is_reordering_custom
    assert not window.custom_rotation_combo.isEnabled()
    old_settings = window.page_settings[0].clone()
    window.set_selected_custom_rotation(1)
    assert window.page_settings[0] == old_settings
    window.page_view.cancel_custom_reorder()
    window._custom_reorder_cancelled()
    assert window.custom_rotation_combo.isEnabled()
