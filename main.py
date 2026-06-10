import sys
import os

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont

from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PhotoForge")
    app.setOrganizationName("PhotoForge")

    font = QFont("Microsoft YaHei", 9)
    app.setFont(font)

    app.setStyleSheet("""
        QMainWindow, QWidget {
            background-color: #ffffff;
            color: #333333;
        }
        QTabWidget::pane {
            border: 1px solid #ddd;
            background: white;
        }
        QTabBar::tab {
            background: #f5f5f5;
            padding: 8px 16px;
            border: 1px solid #ddd;
            border-bottom: none;
            margin-right: 2px;
        }
        QTabBar::tab:selected {
            background: white;
            border-bottom: 2px solid #3498db;
        }
        QGroupBox {
            border: 1px solid #ddd;
            border-radius: 6px;
            margin-top: 12px;
            padding-top: 12px;
            font-weight: bold;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
        }
        QPushButton {
            border: none;
            border-radius: 4px;
            padding: 6px 12px;
            background: #f0f0f0;
        }
        QPushButton:hover {
            background: #e0e0e0;
        }
        QPushButton:pressed {
            background: #d0d0d0;
        }
        QLineEdit, QTextEdit, QSpinBox, QComboBox, QDateEdit, QListWidget {
            border: 1px solid #ccc;
            border-radius: 4px;
            padding: 4px 8px;
            background: white;
            selection-background-color: #3498db;
        }
        QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QListWidget:focus {
            border-color: #3498db;
        }
        QProgressBar {
            border: 1px solid #ccc;
            border-radius: 4px;
            text-align: center;
            height: 18px;
        }
        QProgressBar::chunk {
            background-color: #3498db;
            border-radius: 3px;
        }
        QScrollBar:vertical {
            background: #f0f0f0;
            width: 10px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #c0c0c0;
            min-height: 30px;
            border-radius: 5px;
        }
        QScrollBar::handle:vertical:hover {
            background: #a0a0a0;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
        }
        QStatusBar {
            background: #f5f5f5;
            border-top: 1px solid #ddd;
        }
        QToolBar {
            background: #f8f8f8;
            border-bottom: 1px solid #ddd;
            padding: 4px;
        }
        QToolBar QToolButton {
            padding: 4px 10px;
            border-radius: 4px;
        }
        QToolBar QToolButton:hover {
            background: #e0e0e0;
        }
        QMenu {
            background: white;
            border: 1px solid #ddd;
            padding: 4px 0;
        }
        QMenu::item {
            padding: 6px 24px;
        }
        QMenu::item:selected {
            background: #3498db;
            color: white;
        }
        QCheckBox {
            spacing: 8px;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
        }
        QCheckBox::indicator:checked {
            background: #3498db;
            border: 1px solid #3498db;
        }
        QSlider::groove:horizontal {
            height: 4px;
            background: #ddd;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            width: 14px;
            height: 14px;
            margin: -5px 0;
            background: #3498db;
            border-radius: 7px;
        }
    """)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
