"""
EKFlow — Entry Point
=====================
Creates the Qt application, sets the global font, and launches MainWindow.

Run with:
    python main.py
  or, from inside the project:
    .venv/bin/python main.py
"""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont

from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("EKFlow")
    app.setApplicationDisplayName("EKFlow")
    app.setApplicationVersion("0.1.0")

    # Prefer Inter; fall back gracefully to system sans-serif.
    font = QFont("Inter")
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPointSize(13)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
