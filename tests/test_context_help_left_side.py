"""The shared '?' help is placed to the left of its control."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QBoxLayout, QPushButton, QWidget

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


def assert_help_is_on_left(control):
    wrapper = getattr(control, "_context_help_wrapper")
    help_button = getattr(control, "_context_help_button")
    assert isinstance(wrapper, QWidget)
    assert isinstance(help_button, QPushButton)
    row = wrapper.layout().itemAt(0).layout()
    assert isinstance(row, QBoxLayout)
    assert row.count() == 2
    assert row.itemAt(0).widget() is help_button
    assert row.itemAt(1).widget() is control
    assert help_button.text() == "?"
    assert help_button.width() == 24


def test_all_existing_action_help_buttons_are_on_left(window):
    found = [
        button for button in window.findChildren(QPushButton)
        if getattr(button, "_context_help_button", None) is not None
    ]
    assert len(found) >= 10
    for button in found:
        assert_help_is_on_left(button)


def test_rotation_combo_help_is_also_on_left(window):
    assert_help_is_on_left(window.custom_rotation_combo)
