import importlib


def test_application_startup_module_imports() -> None:
    module = importlib.import_module("pdf_workbench.__main__")
    assert callable(module.main)


def test_window_title_matches_package_version() -> None:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from pdf_workbench import __version__
    from pdf_workbench.gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        assert window.windowTitle() == f"PDF Workbench v{__version__}"
    finally:
        window.close()
