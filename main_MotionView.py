"""
MotionView - Acceleration Sensor Visualization Tool
Stage: PySide6 minimal window
"""
import sys
from PySide6.QtWidgets import QApplication, QMainWindow

from core.config import APP_NAME, APP_VERSION


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  v{APP_VERSION}")
        self.resize(800, 600)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
