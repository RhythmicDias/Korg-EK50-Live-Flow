from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QDialog, QHBoxLayout, QFrame, QComboBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

class ChordVisualizerWidget(QFrame):
    """A small widget to display the currently playing chord."""
    
    expand_requested = pyqtSignal()
    filter_changed = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("chord_widget")
        self.setMinimumHeight(80)
        self.setStyleSheet("""
            QFrame#chord_widget {
                background-color: #1a1d23;
                border: 1px solid #2e3340;
                border-radius: 8px;
            }
            QLabel#chord_display {
                color: #e8eaf0;
                font-size: 32px;
                font-weight: bold;
                letter-spacing: 2px;
            }
            QPushButton#expand_btn {
                background: transparent;
                color: #8b90a0;
                font-size: 10px;
                border: none;
            }
            QPushButton#expand_btn:hover {
                color: #fdbb2d;
            }
            QComboBox {
                background-color: #12141a;
                color: #8b90a0;
                border: 1px solid #2e3340;
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 10px;
            }
            QComboBox::drop-down { border: none; }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        
        # Header row
        header = QHBoxLayout()
        title = QLabel("CHORD")
        title.setStyleSheet("color: #8b90a0; font-size: 10px; font-weight: bold;")
        
        self.expand_btn = QPushButton("⛶ Pop-out")
        self.expand_btn.setObjectName("expand_btn")
        self.expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.expand_btn.clicked.connect(self.expand_requested.emit)
        
        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            "Physical Keys (Ch 1-4)",
            "LOWER Only (Ch 4)",
            "UPPER 1 Only (Ch 1)",
            "All Channels"
        ])
        self.filter_combo.currentIndexChanged.connect(self._on_filter_change)
        
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.filter_combo)
        header.addWidget(self.expand_btn)
        
        # Chord display
        self.chord_label = QLabel("—")
        self.chord_label.setObjectName("chord_display")
        self.chord_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addLayout(header)
        layout.addWidget(self.chord_label)
        
    def set_chord(self, chord_name: str):
        if not chord_name:
            self.chord_label.setText("—")
        else:
            self.chord_label.setText(chord_name)
            
    def _on_filter_change(self, idx: int):
        # 0: Ch 1-4, 1: Ch 4, 2: Ch 1, 3: All
        val_map = {0: -2, 1: 3, 2: 0, 3: -1}
        self.filter_changed.emit(val_map[idx])


class ChordVisualizerWindow(QDialog):
    """A large, floating, resizable window for dual monitors."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Korg EK50 Live Flow - Visualizer")
        self.setMinimumSize(400, 300)
        self.setStyleSheet("""
            QDialog {
                background-color: #0d0f14;
            }
            QLabel#main_chord {
                color: #fdbb2d;
                font-size: 120px;
                font-weight: 900;
            }
            QPushButton#fit_btn {
                background-color: #1a1d23;
                color: #8b90a0;
                border: 1px solid #2e3340;
                border-radius: 4px;
                padding: 4px 8px;
            }
            QPushButton#fit_btn:checked {
                background-color: #fdbb2d;
                color: #1a1100;
            }
        """)
        
        self._auto_fit = False
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.addStretch()
        self.fit_btn = QPushButton("⇲ Auto-Fit Text")
        self.fit_btn.setObjectName("fit_btn")
        self.fit_btn.setCheckable(True)
        self.fit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fit_btn.clicked.connect(self._toggle_fit)
        toolbar.addWidget(self.fit_btn)
        
        main_layout.addLayout(toolbar)
        
        # Chord label
        self.chord_label = QLabel("—")
        self.chord_label.setObjectName("main_chord")
        self.chord_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.chord_label, stretch=1)
        
    def _toggle_fit(self, checked: bool):
        self._auto_fit = checked
        if not checked:
            # Restore default size
            self.chord_label.setStyleSheet("font-size: 120px;")
        else:
            self._fit_text()
            
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._auto_fit:
            self._fit_text()
            
    def _fit_text(self):
        # Dynamically calculate font size based on label height and width
        h = self.chord_label.height()
        w = self.chord_label.width()
        # Text usually looks good at ~60% of height, but respect width too
        # Assume max 8 characters like "Cmaj7/G"
        size = min(int(h * 0.7), int(w / 4))
        if size < 20: size = 20
        self.chord_label.setStyleSheet(f"font-size: {size}px;")
        
    def set_chord(self, chord_name: str):
        if not chord_name:
            self.chord_label.setText("—")
        else:
            self.chord_label.setText(chord_name)
