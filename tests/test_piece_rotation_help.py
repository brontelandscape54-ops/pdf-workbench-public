"""Expandable explanation for per-piece rotation in the manual tab."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from pdf_workbench.gui.context_help import install_context_help
from pdf_workbench.gui.custom_first import install_custom_first
from pdf_workbench.gui.recursive_auto_split import install_recursive_auto_split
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
    install_recursive_auto_split(result)
    install_context_help(result)
    install_custom_first(result)
    yield result
    result.close()


def _rotation_help(window):
    combo = window.custom_rotation_combo
    help_button = getattr(combo, "_context_help_button", None)
    wrapper = getattr(combo, "_context_help_wrapper", None)
    assert isinstance(help_button, QPushButton)
    assert isinstance(wrapper, QWidget)
    labels = [label for label in wrapper.findChildren(QLabel) if label.text()]
    assert len(labels) == 1
    return combo, help_button, wrapper, labels[0]


def test_rotation_help_is_collapsed_and_explains_ocr_transform(window):
    combo, help_button, wrapper, label = _rotation_help(window)
    assert help_button.text() == "?"
    assert help_button.isCheckable()
    assert label.isHidden()
    assert "元PDF" in label.text()
    assert "右90°" in label.text()
    assert "複数コマ" in label.text()
    assert "Restore OCR Results" in label.text()
    assert "別の回転" in label.text()
    assert wrapper.findChildren(type(combo)).count(combo) == 1


def test_rotation_help_opens_and_closes_without_changing_angle(window):
    combo, help_button, wrapper, label = _rotation_help(window)
    window._set_custom_controls_visible(True)
    assert not wrapper.isHidden()
    original_index = combo.currentIndex()
    help_button.click()
    assert not label.isHidden()
    assert combo.currentIndex() == original_index
    help_button.click()
    assert label.isHidden()
    assert combo.currentIndex() == original_index


def test_rotation_help_follows_custom_visibility_and_existing_help_survives(window):
    combo, help_button, wrapper, label = _rotation_help(window)
    window._set_custom_controls_visible(True)
    assert not wrapper.isHidden()
    window._set_custom_controls_visible(False)
    assert wrapper.isHidden()
    window._set_custom_controls_visible(True)
    assert not wrapper.isHidden()
    old_help_button = getattr(window.custom_reset_button, "_context_help_button", None)
    assert isinstance(old_help_button, QPushButton)
    assert old_help_button.text() == "?"
    assert not help_button.isChecked()
