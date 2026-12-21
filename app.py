import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


APP_VERSION = "1.0.0-alpha.3"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ASCII Converter")
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("ASCII Converter")
    window = MainWindow()
    window.setWindowTitle(f"ASCII Converter · v{APP_VERSION}")
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
