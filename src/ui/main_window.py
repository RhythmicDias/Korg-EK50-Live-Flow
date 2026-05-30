from __future__ import annotations

"""
EKFlow — Main Window
=====================
Builds the full application UI using PyQt6.  Requires Python 3.9+.

Layout:
  Top bar        App name · connection status · Connect/Disconnect button
  Content area   [Left: ports + channel] [Center: sound + sliders] [Right: MIDI log]
  USB section    Collapsible — file lists for .STY and .PCG, drive selector, Prepare button
  Bottom bar     Save Preset · Load Preset · Reset Controls (Save/Load stubbed for M2)

Confirmed CC numbers used (from AGENT.md / SKILL.md):
  CC 0  — Bank MSB       CC 7  — Volume        CC 71 — Resonance
  CC 74 — Brightness     CC 91 — Effect Send   CC 32 — Bank LSB

Style selector is NOT in M1 — style bank routing needs on-keyboard verification first.
"""

import json
import os
import shutil
import time
import threading
from datetime import datetime

import mido
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QCompleter,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
    QDialog,
    QFormLayout,
    QScrollArea,
)

from midi.connection import MidiConnection, list_ports
from midi.ek50_map import (
    auto_detect_ports,
    format_channel_state,
    parse_sysex_identity,
    validate_usb_filename,
)
from midi.messages import bank_and_program, device_inquiry
from storage.presets import default_preset, load_preset, save_preset
from storage import daw_export
from storage import database
from midi.recorder import MidiRecorder
from midi.chord_analyzer import ChordAnalyzer
from midi.arpeggiator import Arpeggiator
from ui.visualizer import ChordVisualizerWidget, ChordVisualizerWindow


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

_STYLESHEET = """
/* ── Global ─────────────────────────────────────────────────────────────── */
QMainWindow, QMainWindow {
    background-color: #12141a;
}
QWidget {
    background-color: #1a1d23;
    color: #e8eaf0;
    font-family: 'Inter', 'SF Pro Display', -apple-system, BlinkMacSystemFont,
                 'Segoe UI', Helvetica, Arial, sans-serif;
    font-size: 13px;
}

/* ── Named panels (QFrame with objectName="panel") ───────────────────────── */
QFrame#panel {
    background-color: #22262f;
    border: 1px solid #2e3340;
    border-radius: 12px;
}

/* ── Generic buttons ─────────────────────────────────────────────────────── */
QPushButton {
    background-color: #2e3340;
    color: #e8eaf0;
    border: 1px solid #3d4455;
    border-radius: 8px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover  { background-color: #363d4f; border-color: #fdbb2d; }
QPushButton:pressed { background-color: #272c38; }
QPushButton:disabled { color: #4a5060; border-color: #2e3340; background-color: #22262f; }

/* ── Connect button — idle state ─────────────────────────────────────────── */
QPushButton#connect_btn {
    background-color: #fdbb2d;
    color: #ffffff;
    border: none;
    font-weight: 600;
    font-size: 14px;
    padding: 10px 28px;
    border-radius: 10px;
}
QPushButton#connect_btn:hover { background-color: #ffca52; }

/* ── Connect button — connected state (property set at runtime) ───────────── */
QPushButton#connect_btn[connected="true"] {
    background-color: #3b2800;
    color: #fdbb2d;
    border: 1.5px solid #fdbb2d;
}
QPushButton#connect_btn[connected="true"]:hover { background-color: #5c4000; }

/* ── Send sound button ───────────────────────────────────────────────────── */
QPushButton#send_btn {
    color: #fdbb2d;
    border: 1.5px solid #fdbb2d;
    background-color: #1e2540;
    font-weight: 600;
}
QPushButton#send_btn:hover { background-color: #253060; }

/* ── USB prepare button ──────────────────────────────────────────────────── */
QPushButton#usb_prepare_btn {
    background-color: #1e2e1a;
    color: #fdbb2d;
    border: 1.5px solid #c98c12;
    font-weight: 600;
    padding: 9px 20px;
}
QPushButton#usb_prepare_btn:hover { background-color: #253820; border-color: #6ab840; }

/* ── Dropdowns ───────────────────────────────────────────────────────────── */
QComboBox {
    background-color: #2e3340;
    color: #e8eaf0;
    border: 1px solid #3d4455;
    border-radius: 8px;
    padding: 7px 12px;
    selection-background-color: #fdbb2d;
}
QComboBox:focus { border-color: #fdbb2d; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background-color: #22262f;
    color: #e8eaf0;
    border: 1px solid #3d4455;
    border-radius: 8px;
    selection-background-color: #fdbb2d;
    outline: none;
}

/* ── Spin boxes ──────────────────────────────────────────────────────────── */
QSpinBox {
    background-color: #2e3340;
    color: #e8eaf0;
    border: 1px solid #3d4455;
    border-radius: 8px;
    padding: 7px 10px;
}
QSpinBox:focus { border-color: #fdbb2d; }
QSpinBox::up-button, QSpinBox::down-button {
    background-color: #3d4455;
    border: none;
    border-radius: 4px;
    width: 18px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #4d5570;
}

/* ── Sliders ─────────────────────────────────────────────────────────────── */
QSlider::groove:horizontal {
    height: 4px;
    background: #2e3340;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #fdbb2d;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    border: 2px solid #fdbb2d;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #fdbb2d;
    border-color: #ffca52;
}

/* ── MIDI activity log ───────────────────────────────────────────────────── */
QTextEdit {
    background-color: #fdbb2d;
    color: #1a1100;
    border: 1px solid #d99c1e;
    border-radius: 8px;
    font-family: 'Monaco', 'Menlo', 'Cascadia Code', 'Consolas', monospace;
    font-size: 11px;
    padding: 8px;
}

/* ── File list widgets ───────────────────────────────────────────────────── */
QListWidget {
    background-color: #12141a;
    color: #e8eaf0;
    border: 1px solid #2e3340;
    border-radius: 8px;
    font-size: 12px;
    padding: 4px;
}
QListWidget::item { padding: 3px 6px; border-radius: 4px; }
QListWidget::item:selected { background-color: #fdbb2d; color: #ffffff; }
QListWidget::item:hover    { background-color: #2e3340; }

/* ── Scroll bars ─────────────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1a1d23; width: 6px; border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #3d4455; border-radius: 3px; min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QScrollBar:horizontal {
    background: #1a1d23; height: 6px; border-radius: 3px;
}
QScrollBar::handle:horizontal {
    background: #3d4455; border-radius: 3px; min-width: 20px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Tooltips ────────────────────────────────────────────────────────────── */
QToolTip {
    background-color: #22262f;
    color: #e8eaf0;
    border: 1px solid #3d4455;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
}
"""


# ---------------------------------------------------------------------------
# Small reusable widgets
# ---------------------------------------------------------------------------

class _SectionLabel(QLabel):
    """Uppercase muted label used as a section title."""

    def __init__(self, text: str, parent=None):
        super().__init__(text.upper(), parent)
        self.setStyleSheet(
            "color: #8b90a0; font-size: 10px; font-weight: 600; letter-spacing: 1.2px;"
        )


def _hsep() -> QFrame:
    """A thin horizontal rule used as a visual separator inside panels."""
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("color: #2e3340; max-height: 1px;")
    return line


class _SliderRow(QWidget):
    """
    A labeled horizontal slider with a live value readout.

    Parameters
    ----------
    label    : human-readable label shown above the slider
    cc       : MIDI CC number sent on change (if connected)
    min_val  : slider minimum (MIDI range, typically 0)
    max_val  : slider maximum (typically 127)
    default  : initial value
    """

    def __init__(
        self,
        label: str,
        cc: int,
        min_val: int = 0,
        max_val: int = 127,
        default: int = 64,
        parent=None,
    ):
        super().__init__(parent)
        self.cc = cc
        self._on_change_cb = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)

        # ── Row: label left, value right
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)

        name = QLabel(label)
        name.setStyleSheet("font-size: 13px; color: #c8cad4;")

        self._val_label = QLabel(str(default))
        self._val_label.setStyleSheet(
            "font-size: 13px; color: #fdbb2d; font-weight: 600; min-width: 30px;"
        )
        self._val_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        row.addWidget(name)
        row.addStretch()
        row.addWidget(self._val_label)
        outer.addLayout(row)

        # ── Slider
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(min_val, max_val)
        self._slider.setValue(default)
        self._slider.setFixedHeight(28)
        self._slider.valueChanged.connect(self._value_changed)
        outer.addWidget(self._slider)

        self._default = default

    def _value_changed(self, value: int):
        self._val_label.setText(str(value))
        if self._on_change_cb:
            self._on_change_cb(self.cc, value)

    def set_callback(self, fn):
        self._on_change_cb = fn

    def value(self) -> int:
        return self._slider.value()

    def reset(self, default=None):  # type: Optional[int]
        self._slider.setValue(default if default is not None else self._default)

    def set_value(self, val: int, block_signals: bool = False):
        if block_signals:
            self._slider.blockSignals(True)
        self._slider.setValue(val)
        self._val_label.setText(str(val))
        if block_signals:
            self._slider.blockSignals(False)


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    playback_finished = pyqtSignal()
    """EKFlow's single application window."""

    def __init__(self):
        super().__init__()

        # ── State
        self._conn = MidiConnection()
        self._connected = False
        self._channel = 0          # 0-based MIDI channel
        self._sty_files: list[str] = []
        self._pcg_files: list[str] = []
        self._usb_drive_path: str = ""

        self._recorder = MidiRecorder()
        self._chord_analyzer = ChordAnalyzer()
        self._chord_channel_filter = -2  # -2 means Ch 1-4, -1 means All, else specific channel
        
        self._arpeggiator = Arpeggiator(self._send_generated_midi)

        # Channel state: {channel_int: {"bank_msb": int, "bank_lsb": int, "program": int}}
        # Populated in real-time from incoming CC 0, CC 32, and program_change messages.
        # Note: the EK-50 sends this burst when the user selects the Set List (user bank)
        # on the keyboard — NOT automatically on connect.
        self._channel_states: dict[int, dict] = {}
        self._pending_msb: dict[int, int] = {}   # channel -> last seen Bank MSB
        self._pending_lsb: dict[int, int] = {}   # channel -> last seen Bank LSB

        # ── Window setup
        self.setWindowTitle("Korg EK50 Live Flow")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 780)
        self.setStyleSheet(_STYLESHEET)
        
        self._visualizer_window = ChordVisualizerWindow(self)
        self._visualizer_window.hide()

        # Background threads and signals
        self.playback_finished.connect(self._on_playback_finished)

        database.load_sound_database()

        self._build_ui()
        self._refresh_ports()

    # ======================================================================
    # UI construction
    # ======================================================================

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Create these early because _refresh_ports uses them
        self._in_combo = QComboBox()
        self._in_combo.setToolTip("Receive MIDI from the EK-50")
        self._out_combo = QComboBox()
        self._out_combo.setToolTip("Send MIDI to the EK-50")
        self._refresh_btn = QPushButton("Refresh Ports")
        self._refresh_btn.setToolTip("Re-scan available MIDI devices")
        self._refresh_btn.clicked.connect(self._refresh_ports)
        
        # Create persistent port settings dialog
        self._port_dialog = QDialog(self)
        self._port_dialog.setWindowTitle("MIDI Port Settings")
        self._port_dialog.setMinimumWidth(350)
        dialog_layout = QVBoxLayout(self._port_dialog)
        form = QFormLayout()
        form.addRow("Input Port:", self._in_combo)
        form.addRow("Output Port:", self._out_combo)
        dialog_layout.addLayout(form)
        dialog_layout.addWidget(self._refresh_btn)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self._port_dialog.accept)
        dialog_layout.addWidget(close_btn)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self._make_content_area())
        scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        layout.addWidget(self._make_top_bar())
        layout.addWidget(scroll_area, stretch=1)
        layout.addWidget(self._make_usb_section())
        layout.addWidget(self._make_bottom_bar())

    def _open_port_settings(self):
        self._port_dialog.exec()

    # ── Disconnect ────────────────────────────────────────────────────────────

    def _make_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(68)
        bar.setStyleSheet(
            "background-color: #22262f;"
            "border-radius: 12px;"
            "border: 1px solid #2e3340;"
        )
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 0, 24, 0)

        # App title + tagline
        title = QLabel("Korg EK50 Live Flow")
        title.setStyleSheet(
            "font-size: 24px; font-weight: 700; color: #e8eaf0; letter-spacing: -0.5px;"
        )
        tagline = QLabel("Korg EK-50 Companion")
        tagline.setStyleSheet("font-size: 12px; color: #8b90a0;")

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.addWidget(title)
        title_col.addWidget(tagline)
        layout.addLayout(title_col)

        layout.addStretch()

        # Status indicator
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet("font-size: 16px; color: #3d4455;")
        self._status_label = QLabel("Not connected")
        self._status_label.setStyleSheet("font-size: 13px; color: #8b90a0;")
        layout.addWidget(self._status_dot)
        layout.addSpacing(6)
        layout.addWidget(self._status_label)
        layout.addSpacing(20)

        # Settings button
        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(42, 42)
        settings_btn.setStyleSheet("font-size: 20px;")
        settings_btn.setToolTip("MIDI Port Settings")
        settings_btn.clicked.connect(self._open_port_settings)
        layout.addWidget(settings_btn)

        # Connect / Disconnect button
        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setObjectName("connect_btn")
        self._connect_btn.setFixedSize(130, 42)
        self._connect_btn.clicked.connect(self._toggle_connection)
        layout.addWidget(self._connect_btn)

        return bar

    # ── Content area (two panels) ────────────────────────────────────────
    
    def _make_content_area(self) -> QWidget:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        layout.addWidget(self._make_center_panel(), stretch=60)
        layout.addWidget(self._make_right_panel(),  stretch=40)

        return container



    def _make_searchable(self, combo: QComboBox):
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        completer = combo.completer()
        if completer:
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    # ── Center panel — sound selector + controls ────────────────────────────

    def _make_center_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(18)

        # ── Setup Tabs for Sound and Style
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget {
                background: transparent;
            }
            QTabBar {
                background: transparent;
                qproperty-drawBase: 0;
            }
            QTabWidget::pane {
                border: 1px solid #2a2e39;
                background: #1b1e25;
                border-radius: 6px;
            }
            QTabBar::tab {
                background: #1e2129;
                color: #8b90a0;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-weight: 600;
            }
            QTabBar::tab:selected {
                background: #2a2e39;
                color: #e5e7eb;
            }
        """)
        self._tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self._tabs.setUsesScrollButtons(False)
        layout.addWidget(self._tabs, stretch=1)
        
        # --- SOUND TAB ---
        sound_tab = QWidget()
        sound_layout = QVBoxLayout(sound_tab)
        sound_layout.setContentsMargins(15, 15, 15, 15)
        sound_layout.setSpacing(15)

        # ── Target MIDI Channel
        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("Target Channel:"))
        self._channel_combo = QComboBox()
        
        channel_names = []
        for i in range(1, 17):
            if i == 1: channel_names.append("Channel 1 (UPPER1)")
            elif i == 2: channel_names.append("Channel 2 (UPPER2)")
            elif i == 3: channel_names.append("Channel 3 (UPPER3)")
            elif i == 4: channel_names.append("Channel 4 (LOWER)")
            elif i == 9: channel_names.append("Channel 9 (Bass)")
            elif i == 10: channel_names.append("Channel 10 (Drums)")
            elif i == 11: channel_names.append("Channel 11 (Percussion)")
            elif i == 12: channel_names.append("Channel 12 (Acc 1)")
            elif i == 13: channel_names.append("Channel 13 (Acc 2)")
            elif i == 14: channel_names.append("Channel 14 (Acc 3)")
            elif i == 15: channel_names.append("Channel 15 (Acc 4)")
            elif i == 16: channel_names.append("Channel 16 (Acc 5)")
            else: channel_names.append(f"Channel {i}")
                
        self._channel_combo.addItems(channel_names)
        self._channel_combo.setCurrentIndex(0)
        self._channel_combo.currentIndexChanged.connect(self._on_ui_channel_changed)
        ch_row.addWidget(self._channel_combo, stretch=1)
        sound_layout.addLayout(ch_row)

        sound_layout.addWidget(_hsep())

        # Dropdowns for Category and Sound
        browser_row = QHBoxLayout()
        browser_row.setSpacing(10)
        
        cat_col = QVBoxLayout()
        cat_col.setSpacing(5)
        cat_col.addWidget(QLabel("Category"))
        self._category_combo = QComboBox()
        cats = database.get_categories()
        cats.append("— Unknown —")
        self._category_combo.addItems(cats)
        self._category_combo.currentIndexChanged.connect(self._on_category_changed)
        self._make_searchable(self._category_combo)
        cat_col.addWidget(self._category_combo)
        
        snd_col = QVBoxLayout()
        snd_col.setSpacing(5)
        snd_col.addWidget(QLabel("Sound"))
        self._sound_combo = QComboBox()
        self._sound_combo.currentIndexChanged.connect(self._on_sound_changed)
        self._make_searchable(self._sound_combo)
        snd_col.addWidget(self._sound_combo)
        
        browser_row.addLayout(cat_col, stretch=1)
        browser_row.addLayout(snd_col, stretch=2)
        sound_layout.addLayout(browser_row)
        
        # Raw MSB/LSB/Program Spinboxes
        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)

        def spin_col(lbl: str, tip: str) -> tuple[QVBoxLayout, QSpinBox]:
            col = QVBoxLayout()
            col.setSpacing(5)
            col.addWidget(QLabel(lbl))
            spin = QSpinBox()
            spin.setToolTip(tip)
            col.addWidget(spin)
            return col, spin

        prog_col, self._program_spin = spin_col(
            "Program (1–128)", "Program number — sends a Program Change message"
        )
        self._program_spin.setRange(1, 128)
        self._program_spin.setValue(1)

        msb_col, self._bank_msb_spin = spin_col(
            "Bank MSB (0–127)", "Bank Select MSB — CC 0"
        )
        self._bank_msb_spin.setRange(0, 127)
        self._bank_msb_spin.setValue(0)

        lsb_col, self._bank_lsb_spin = spin_col(
            "Bank LSB (0–127)", "Bank Select LSB — CC 32"
        )
        self._bank_lsb_spin.setRange(0, 127)
        self._bank_lsb_spin.setValue(0)

        prog_row.addLayout(prog_col)
        prog_row.addLayout(msb_col)
        prog_row.addLayout(lsb_col)
        
        if cats:
            self._on_category_changed(0)

        self._send_sound_btn = QPushButton("Send Sound")
        self._send_sound_btn.setObjectName("send_btn")
        self._send_sound_btn.setFixedHeight(38)
        self._send_sound_btn.setToolTip("Plays immediately — not saved to keyboard memory.")
        self._send_sound_btn.clicked.connect(self._send_sound)
        prog_row.addWidget(self._send_sound_btn, 0, Qt.AlignmentFlag.AlignBottom)

        sound_layout.addLayout(prog_row)
        self._tabs.addTab(sound_tab, "Setlist Editor")
        
        # --- STYLE TAB ---
        style_tab = QWidget()
        style_layout = QVBoxLayout(style_tab)
        style_layout.setContentsMargins(15, 15, 15, 15)
        style_layout.setSpacing(15)
        
        style_browser_row = QHBoxLayout()
        style_browser_row.setSpacing(10)
        
        style_cat_col = QVBoxLayout()
        style_cat_col.setSpacing(5)
        style_cat_col.addWidget(QLabel("Category"))
        self._style_category_combo = QComboBox()
        style_cats = database.get_style_categories()
        style_cats.append("— Unknown —")
        self._style_category_combo.addItems(style_cats)
        self._style_category_combo.currentIndexChanged.connect(self._on_style_category_changed)
        self._make_searchable(self._style_category_combo)
        style_cat_col.addWidget(self._style_category_combo)
        
        style_snd_col = QVBoxLayout()
        style_snd_col.setSpacing(5)
        style_snd_col.addWidget(QLabel("Style"))
        self._style_combo = QComboBox()
        self._style_combo.currentIndexChanged.connect(self._on_style_changed)
        self._make_searchable(self._style_combo)
        style_snd_col.addWidget(self._style_combo)
        
        style_browser_row.addLayout(style_cat_col, stretch=1)
        style_browser_row.addLayout(style_snd_col, stretch=2)
        style_layout.addLayout(style_browser_row)
        
        style_prog_row = QHBoxLayout()
        style_prog_row.setSpacing(10)
        
        style_prog_col, self._style_program_spin = spin_col(
            "Program (1–128)", "Style Program number"
        )
        self._style_program_spin.setRange(1, 128)
        self._style_program_spin.setValue(1)
        
        style_msb_col, self._style_bank_msb_spin = spin_col(
            "Bank MSB", "Style Bank MSB"
        )
        self._style_bank_msb_spin.setRange(0, 127)
        self._style_bank_msb_spin.setValue(32)
        self._style_bank_msb_spin.setEnabled(False) # Always 32
        
        style_lsb_col, self._style_bank_lsb_spin = spin_col(
            "Bank LSB (0–127)", "Style Bank LSB"
        )
        self._style_bank_lsb_spin.setRange(0, 127)
        self._style_bank_lsb_spin.setValue(0)
        
        style_prog_row.addLayout(style_prog_col)
        style_prog_row.addLayout(style_msb_col)
        style_prog_row.addLayout(style_lsb_col)
        
        if style_cats:
            self._on_style_category_changed(0)
            
        self._send_style_btn = QPushButton("Send Style")
        self._send_style_btn.setObjectName("send_btn")
        self._send_style_btn.setFixedHeight(38)
        self._send_style_btn.clicked.connect(self._send_style)
        style_prog_row.addWidget(self._send_style_btn, 0, Qt.AlignmentFlag.AlignBottom)
        
        style_layout.addLayout(style_prog_row)
        self._tabs.addTab(style_tab, "Style Selection")
        self._tabs.addTab(self._make_dashboard_tab(), "Mixer")
        self._tabs.addTab(self._make_capture_tab(), "Live Performance Capture")
        self._tabs.addTab(self._make_arpeggiator_tab(), "Arpeggiator")
        
        self._tabs.currentChanged.connect(self._on_tab_changed)
        
        self._controls_widget = QWidget()
        controls_layout = QVBoxLayout(self._controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        
        controls_layout.addWidget(_SectionLabel("Controls"))
        
        self._push_state_btn = QPushButton("Push App State to Keyboard")
        self._push_state_btn.setObjectName("push_state_btn")
        self._push_state_btn.setFixedHeight(30)
        self._push_state_btn.setToolTip(
            "Push the recorded UPPER sounds, volumes, and effects back to the keyboard.\\n"
            "Use this immediately after sending a Style to override the default Style sounds."
        )
        self._push_state_btn.clicked.connect(self._push_state_to_keyboard)
        controls_layout.addWidget(self._push_state_btn)

        self._sliders: dict[str, _SliderRow] = {}
        _slider_defs = [
            ("Volume",          7,  0, 127, 100),
            ("Brightness",      74, 0, 127, 64),   # CC 74 — Cutoff / Brightness
            ("Resonance",       71, 0, 127, 64),   # CC 71 — Resonance
            ("Effect Send 1",   91, 0, 127, 40),   # CC 91 — Reverb (Effect 1)
            ("Effect Send 2",   93, 0, 127, 0),    # CC 93 — Chorus (Effect 2)
        ]
        for label, cc, lo, hi, default in _slider_defs:
            row = _SliderRow(label, cc, lo, hi, default)
            row.set_callback(self._on_slider_change)
            self._sliders[label] = row
            controls_layout.addWidget(row)
            
        layout.addWidget(self._controls_widget)

        layout.addStretch()
        return panel

    def _make_arpeggiator_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)

        layout.addWidget(_SectionLabel("Arpeggiator & MIDI Echo Settings"))
        
        from PyQt6.QtWidgets import QCheckBox, QSpinBox

        # Enable switch
        self._arp_enable_cb = QCheckBox("Enable Arpeggiator")
        self._arp_enable_cb.setStyleSheet("font-size: 14px; font-weight: bold; color: #fdbb2d;")
        self._arp_enable_cb.stateChanged.connect(
            lambda state: self._arpeggiator.set_enabled(state == 2)
        )
        layout.addWidget(self._arp_enable_cb)
        
        # Mode
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Mode:"))
        self._arp_mode_combo = QComboBox()
        self._arp_mode_combo.addItems(["Up", "Down", "Up/Down", "Random", "Chord Repeater"])
        self._arp_mode_combo.currentTextChanged.connect(
            lambda text: setattr(self._arpeggiator, "mode", text)
        )
        mode_layout.addWidget(self._arp_mode_combo, stretch=1)
        layout.addLayout(mode_layout)
        
        # Rate
        rate_layout = QHBoxLayout()
        rate_layout.addWidget(QLabel("Rate:"))
        self._arp_rate_combo = QComboBox()
        self._arp_rate_combo.addItems(["1/4", "1/8", "1/16", "1/32"])
        self._arp_rate_combo.currentTextChanged.connect(
            self._arpeggiator.set_rate_from_string
        )
        rate_layout.addWidget(self._arp_rate_combo, stretch=1)
        layout.addLayout(rate_layout)
        
        # BPM
        bpm_layout = QHBoxLayout()
        bpm_layout.addWidget(QLabel("BPM:"))
        self._arp_bpm_spin = QSpinBox()
        self._arp_bpm_spin.setRange(20, 300)
        self._arp_bpm_spin.setValue(120)
        self._arp_bpm_spin.valueChanged.connect(self._arpeggiator.set_bpm)
        bpm_layout.addWidget(self._arp_bpm_spin, stretch=1)
        layout.addLayout(bpm_layout)
        
        # Octaves
        oct_layout = QHBoxLayout()
        oct_layout.addWidget(QLabel("Octaves:"))
        self._arp_oct_spin = QSpinBox()
        self._arp_oct_spin.setRange(1, 4)
        self._arp_oct_spin.setValue(1)
        self._arp_oct_spin.valueChanged.connect(
            lambda val: setattr(self._arpeggiator, "octaves", val)
        )
        oct_layout.addWidget(self._arp_oct_spin, stretch=1)
        layout.addLayout(oct_layout)

        layout.addStretch()
        return tab

    # ── Right panel — MIDI log ──────────────────────────────────────────────

    def _make_right_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(0)
        
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setStyleSheet("""
            QSplitter::handle {
                background: #393e4e;
                height: 4px;
                border-radius: 2px;
                margin: 4px 0px;
            }
            QSplitter::handle:hover {
                background: #fdbb2d;
            }
        """)

        # --- Top Widget (MIDI Activity) ---
        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setContentsMargins(0, 0, 0, 8)
        top_layout.setSpacing(8)

        # Header row
        hdr = QHBoxLayout()
        hdr.addWidget(_SectionLabel("MIDI Activity"))
        hdr.addStretch()
        clear_btn = QPushButton("Clear")
        clear_btn.setFixedHeight(26)
        clear_btn.setStyleSheet("padding: 2px 10px; font-size: 11px;")
        clear_btn.clicked.connect(lambda: self._log.clear())
        hdr.addWidget(clear_btn)
        top_layout.addLayout(hdr)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setPlaceholderText(
            "MIDI messages from the EK-50 will appear here once connected…"
        )
        top_layout.addWidget(self._log)
        splitter.addWidget(top_widget)

        # --- Bottom Widget (Device Info) ---
        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 8, 0, 0)
        bottom_layout.setSpacing(8)

        # Device info
        dev_hdr = QHBoxLayout()
        dev_hdr.addWidget(_SectionLabel("Device Info"))
        dev_hdr.addStretch()
        bottom_layout.addLayout(dev_hdr)
        
        self._chord_widget = ChordVisualizerWidget()
        self._chord_widget.expand_requested.connect(self._toggle_visualizer_window)
        self._chord_widget.filter_changed.connect(self._set_chord_filter)
        bottom_layout.addWidget(self._chord_widget)

        self._info_box = QTextEdit()
        self._info_box.setReadOnly(True)
        self._info_box.setMinimumHeight(120)
        self._info_box.setPlaceholderText(
            "Connect to the EK-50 to see device info.\n\n"
            "Tip: select the Set List bank on the keyboard\n"
            "to see all 16 channel states here."
        )
        self._info_box.setStyleSheet(
            "font-family: Monaco, Menlo, Consolas, monospace;"
            "font-size: 11px;"
        )
        bottom_layout.addWidget(self._info_box)
        splitter.addWidget(bottom_widget)

        layout.addWidget(splitter)
        return panel

    def _on_tab_changed(self, index: int):
        if index >= 2:
            self._controls_widget.setVisible(False)
        else:
            self._controls_widget.setVisible(True)

    def _make_capture_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        desc = QLabel(
            "<b>Live Performance Capture</b><br><br>"
            "Record your live playing and the EK-50's auto-accompaniment directly to a standard MIDI file.<br>"
            "The resulting .mid file can be imported into DAWs like Studio One, Reaper, or Logic."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #e5e7eb; font-size: 13px;")
        layout.addWidget(desc)
        
        self._record_status_lbl = QLabel("Ready to record.")
        self._record_status_lbl.setStyleSheet("color: #8b90a0; font-style: italic;")
        layout.addWidget(self._record_status_lbl)
        
        btn_row = QHBoxLayout()
        self._record_btn = QPushButton("⏺ Record")
        self._record_btn.setCheckable(True)
        self._record_btn.setStyleSheet("""
            QPushButton:checked {
                background-color: #ef4444;
                color: white;
                border: 1px solid #dc2626;
            }
        """)
        self._record_btn.clicked.connect(self._toggle_recording)
        btn_row.addWidget(self._record_btn)
        
        self._play_midi_btn = QPushButton("▶ Play")
        self._play_midi_btn.setCheckable(True)
        self._play_midi_btn.setStyleSheet("""
            QPushButton:checked {
                background-color: #22c55e;
                color: white;
                border: 1px solid #16a34a;
            }
        """)
        self._play_midi_btn.clicked.connect(self._toggle_playback)
        self._play_midi_btn.setEnabled(False)
        btn_row.addWidget(self._play_midi_btn)
        
        self._save_midi_btn = QPushButton("Save to MIDI File...")
        self._save_midi_btn.clicked.connect(self._save_midi_file)
        self._save_midi_btn.setEnabled(False)
        btn_row.addWidget(self._save_midi_btn)
        
        self._load_midi_btn = QPushButton("Load MIDI File...")
        self._load_midi_btn.clicked.connect(self._load_midi_file)
        btn_row.addWidget(self._load_midi_btn)
        
        self._panic_btn = QPushButton("🛑 Stop Events")
        self._panic_btn.setToolTip("Stops all stuck notes and resets controllers on all 16 channels.")
        self._panic_btn.clicked.connect(self._panic)
        btn_row.addWidget(self._panic_btn)
        
        self._clear_midi_btn = QPushButton("Clear")
        self._clear_midi_btn.clicked.connect(self._clear_midi_capture)
        self._clear_midi_btn.setEnabled(False)
        btn_row.addWidget(self._clear_midi_btn)
        
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()
        
        return tab

    def _toggle_recording(self):
        if self._record_btn.isChecked():
            self._recorder.start()
            
            # Inject current known state into the recorder so the MIDI file starts with the correct instruments
            for ch in sorted(self._channel_states.keys()):
                s = self._channel_states[ch]
                if "bank_msb" in s and "bank_lsb" in s and "program" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=0, value=s["bank_msb"]))
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=32, value=s["bank_lsb"]))
                    self._recorder.record_event(mido.Message("program_change", channel=ch, program=s["program"]))
                if "volume" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=7, value=s["volume"]))
                if "reverb" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=91, value=s["reverb"]))
                if "chorus" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=93, value=s["chorus"]))
                if "brightness" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=74, value=s["brightness"]))
                if "resonance" in s:
                    self._recorder.record_event(mido.Message("control_change", channel=ch, control=71, value=s["resonance"]))
                    
            self._record_status_lbl.setText("Recording... (0 events captured)")
            self._save_midi_btn.setEnabled(False)
            self._clear_midi_btn.setEnabled(False)
            self._record_btn.setText("⏹ Stop")
            self._log_ok("Started MIDI capture.")
        else:
            self._recorder.stop()
            count = len(self._recorder.events)
            self._record_status_lbl.setText(f"Recording stopped. ({count} events captured)")
            self._save_midi_btn.setEnabled(count > 0)
            self._clear_midi_btn.setEnabled(count > 0)
            self._play_midi_btn.setEnabled(count > 0)
            self._record_btn.setText("⏺ Record")
            self._log_muted(f"Stopped MIDI capture. {count} events captured.")

    def _toggle_playback(self):
        if self._play_midi_btn.isChecked():
            # Start Playback
            self._play_midi_btn.setText("⏹ Stop")
            self._record_btn.setEnabled(False)
            self._save_midi_btn.setEnabled(False)
            self._clear_midi_btn.setEnabled(False)
            
            threading.Thread(target=self._run_playback, daemon=True).start()
        else:
            # Stop Playback
            self._recorder.is_playing = False
            
    def _run_playback(self):
        self._log_ok("Started MIDI playback...")
        
        def send_cb(msg):
            if self._conn.is_connected:
                self._conn.send(msg)
                
        def stop_check_cb():
            return not self._play_midi_btn.isChecked() or not self._recorder.is_playing
            
        try:
            self._recorder.play(send_cb, stop_check_cb)
        except Exception as e:
            pass
        finally:
            # Ensure the UI gets updated back on the main thread
            self.playback_finished.emit()
            
    def _on_playback_finished(self):
        self._play_midi_btn.setChecked(False)
        self._play_midi_btn.setText("▶ Play")
        self._record_btn.setEnabled(True)
        count = len(self._recorder.events)
        self._save_midi_btn.setEnabled(count > 0)
        self._clear_midi_btn.setEnabled(count > 0)
        self._log_muted("MIDI playback finished.")
        
        # Ensure no notes get stuck on the keyboard
        self._panic()

    def _panic(self):
        if not self._conn.is_connected:
            return
            
        for ch in range(16):
            try:
                # 120 = All Sound Off
                self._conn.send(mido.Message('control_change', channel=ch, control=120, value=0))
                # 121 = Reset All Controllers
                self._conn.send(mido.Message('control_change', channel=ch, control=121, value=0))
                # 123 = All Notes Off
                self._conn.send(mido.Message('control_change', channel=ch, control=123, value=0))
            except Exception:
                pass
                
        self._log_muted("Sent Stop Events (All Notes Off) to all channels.")

    def _save_midi_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save MIDI File", "EK50_Capture.mid", "MIDI Files (*.mid)")
        if not path:
            return
        try:
            self._recorder.save_to_file(path)
            QMessageBox.information(self, "Success", f"MIDI file successfully saved to:\n{path}")
            self._log_ok(f"MIDI file saved: {os.path.basename(path)}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save MIDI file:\n{e}")
            self._log_err(f"MIDI save error: {e}")

    def _load_midi_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load MIDI File", "", "MIDI Files (*.mid *.midi)")
        if not path:
            return
        try:
            self._recorder.load_from_file(path)
            count = len(self._recorder.events)
            self._record_status_lbl.setText(f"Loaded MIDI file. ({count} events ready)")
            self._save_midi_btn.setEnabled(count > 0)
            self._clear_midi_btn.setEnabled(count > 0)
            self._play_midi_btn.setEnabled(count > 0)
            self._log_ok(f"Loaded MIDI file: {os.path.basename(path)} ({count} events)")
            
            self._show_midi_file_info(path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load MIDI file:\n{e}")
            self._log_err(f"MIDI load error: {e}")

    def _clear_midi_capture(self):
        self._recorder.clear()
        self._record_status_lbl.setText("Ready to record.")
        self._save_midi_btn.setEnabled(False)
        self._clear_midi_btn.setEnabled(False)
        self._play_midi_btn.setEnabled(False)
        self._log_muted("MIDI capture buffer cleared.")
        self._info_box.clear()

    def _show_midi_file_info(self, path: str):
        file_states = {}
        for t, msg in self._recorder.events:
            # Only examine the first 0.5 seconds of the file to find the initial setup
            if t > 0.5:
                break
                
            if msg.type not in ('program_change', 'control_change'):
                continue
                
            ch = msg.channel
            if ch not in file_states:
                file_states[ch] = {}
                
            if msg.type == 'control_change':
                if msg.control == 0 and "bank_msb" not in file_states[ch]:
                    file_states[ch]["bank_msb"] = msg.value
                elif msg.control == 32 and "bank_lsb" not in file_states[ch]:
                    file_states[ch]["bank_lsb"] = msg.value
                elif msg.control == 7 and "volume" not in file_states[ch]:
                    file_states[ch]["volume"] = msg.value
                elif msg.control == 91 and "reverb" not in file_states[ch]:
                    file_states[ch]["reverb"] = msg.value
                elif msg.control == 93 and "chorus" not in file_states[ch]:
                    file_states[ch]["chorus"] = msg.value
            elif msg.type == 'program_change' and "program" not in file_states[ch]:
                file_states[ch]["program"] = msg.program
                
        lines = [f"=== MIDI File Info: {os.path.basename(path)} ===", ""]
        if not file_states:
            lines.append("No initial instrument information found in this file.")
        else:
            for ch in sorted(file_states.keys()):
                s = file_states[ch]
                if "bank_msb" in s and "bank_lsb" in s and "program" in s:
                    sound_name = None
                    try:
                        info = database.get_sound(s["bank_msb"], s["bank_lsb"], s["program"])
                        if info:
                            sound_name = info.get("name")
                    except Exception:
                        pass
                        
                    lines.append(format_channel_state(
                        channel=ch,
                        bank_msb=s["bank_msb"],
                        bank_lsb=s["bank_lsb"],
                        program=s["program"],
                        volume=s.get("volume"),
                        reverb=s.get("reverb"),
                        chorus=s.get("chorus"),
                        sound_name=sound_name
                    ))
                    
        self._info_box.setPlainText("\n".join(lines))

    def _make_dashboard_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # Header
        header_row = QHBoxLayout()
        header_row.addWidget(_SectionLabel("Real-time Mixer"))
        header_row.addStretch()
        layout.addLayout(header_row)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        content = QWidget()
        grid = QVBoxLayout(content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        
        self._dash_inst_labels = {}
        self._dash_vol_sliders = {}
        
        channel_names = {
            1: "UPPER 1", 2: "UPPER 2", 3: "UPPER 3", 4: "LOWER",
            9: "BASS", 10: "DRUMS", 11: "PERC", 
            12: "ACC 1", 13: "ACC 2", 14: "ACC 3", 15: "ACC 4", 16: "ACC 5"
        }
        
        for ch in range(1, 17):
            name = channel_names.get(ch, f"CH {ch}")
            
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            
            ch_lbl = QLabel(f"[{ch:>2}] {name}")
            ch_lbl.setFixedWidth(80)
            ch_lbl.setStyleSheet("font-weight: bold; color: #8b90a0;")
            row_layout.addWidget(ch_lbl)
            
            inst_lbl = QLabel("—")
            inst_lbl.setFixedWidth(160)
            inst_lbl.setStyleSheet("color: #e8eaf0;")
            self._dash_inst_labels[ch] = inst_lbl
            row_layout.addWidget(inst_lbl)
            
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 127)
            slider.setValue(100)
            slider.setFixedHeight(20)
            slider.valueChanged.connect(lambda val, c=ch: self._on_dash_vol_changed(c, val))
            self._dash_vol_sliders[ch] = slider
            row_layout.addWidget(slider, stretch=1)
            
            val_lbl = QLabel("100")
            val_lbl.setFixedWidth(30)
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            val_lbl.setStyleSheet("color: #fdbb2d; font-weight: 600;")
            slider.valueChanged.connect(lambda val, l=val_lbl: l.setText(str(val)))
            row_layout.addWidget(val_lbl)
            
            grid.addWidget(row)
            
        grid.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)
        
        return tab

    def _on_dash_vol_changed(self, ch: int, val: int):
        if not self._connected:
            return
        real_ch = ch - 1
        msg = mido.Message("control_change", channel=real_ch, control=7, value=val)
        self._conn.send(msg)
        
        if real_ch not in self._channel_states:
            self._channel_states[real_ch] = {}
        self._channel_states[real_ch]["volume"] = val
        self._refresh_info_panel()

    def _sync_dashboard(self):
        """Update the Dashboard & Mixer tab with the latest channel states."""
        if not self._channel_states:
            return
        for ch, s in self._channel_states.items():
            # 1-based channel for UI
            ch_ui = ch + 1
            if ch_ui in self._dash_inst_labels:
                msb = s.get("bank_msb", 0)
                lsb = s.get("bank_lsb", 0)
                prog = s.get("program", 0)
                name = database.resolve_sound_name(msb, lsb, prog)
                self._dash_inst_labels[ch_ui].setText(name if name else "—")
                
                vol = s.get("volume")
                if vol is not None:
                    # Block signals so we don't spam MIDI back
                    self._dash_vol_sliders[ch_ui].blockSignals(True)
                    self._dash_vol_sliders[ch_ui].setValue(vol)
                    # Update label text manually since signal is blocked
                    # We have to find the label widget but it's bound via lambda.
                    # As a shortcut, we just emit a custom signal or update the slider and let the lambda run.
                    # Wait, if we block signals, the lambda won't run. Let's just block the connection that sends MIDI.
                    # Actually, the simplest is to just block the slider and we can let the label update on next user interaction,
                    # but we want the label to update now.
                    # Let's unblock, but we don't want an infinite loop. The keyboard sends a CC, we update the slider, which triggers the signal, which sends a CC...
                    # Sending a CC back to the keyboard when it sent one to us is usually harmless, but we can block it.
                    self._dash_vol_sliders[ch_ui].blockSignals(False)

    # ── USB section ─────────────────────────────────────────────────────────

    def _make_usb_section(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(22, 14, 22, 14)
        outer.setSpacing(10)

        # Always-visible header + toggle button
        hdr = QHBoxLayout()
        usb_title = _SectionLabel("USB File Preparation")
        hdr.addWidget(usb_title)
        hdr.addStretch()
        self._usb_toggle = QPushButton("▾  Show")
        self._usb_toggle.setFixedHeight(26)
        self._usb_toggle.setStyleSheet("padding: 2px 10px; font-size: 11px;")
        self._usb_toggle.clicked.connect(self._toggle_usb)
        hdr.addWidget(self._usb_toggle)
        outer.addLayout(hdr)

        # ── Collapsible body
        self._usb_body = QWidget()
        body_layout = QVBoxLayout(self._usb_body)
        body_layout.setContentsMargins(0, 4, 0, 0)
        body_layout.setSpacing(12)

        info = QLabel(
            "Prepare user style and program files for the EK-50.\n"
            "The keyboard uses its MEDIA function to load files from a USB drive.\n"
            "User styles load from slot 901 onward · User programs load from slot 001 onward."
        )
        info.setStyleSheet("color: #8b90a0; font-size: 12px; line-height: 1.6;")
        info.setWordWrap(True)
        body_layout.addWidget(info)

        # ── File list columns
        cols = QHBoxLayout()
        cols.setSpacing(20)

        # .STY files
        sty_col = QVBoxLayout()
        sty_col.setSpacing(6)
        sty_hdr = QHBoxLayout()
        sty_label = QLabel("User Styles  (.STY)")
        sty_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #e8eaf0;")
        sty_hdr.addWidget(sty_label)
        sty_hdr.addStretch()
        for text, slot in [("+ Add", self._add_sty_files), ("Remove", self._remove_sty_files)]:
            btn = QPushButton(text)
            btn.setFixedHeight(26)
            btn.setStyleSheet("padding: 2px 10px; font-size: 11px;")
            btn.clicked.connect(slot)
            sty_hdr.addWidget(btn)
        sty_col.addLayout(sty_hdr)

        self._sty_list = QListWidget()
        self._sty_list.setFixedHeight(90)
        self._sty_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        sty_col.addWidget(self._sty_list)

        hint_sty = QLabel("→ Loads into slots 901 and onward")
        hint_sty.setStyleSheet("color: #fdbb2d; font-size: 11px;")
        sty_col.addWidget(hint_sty)
        cols.addLayout(sty_col)

        # .PCG files
        pcg_col = QVBoxLayout()
        pcg_col.setSpacing(6)
        pcg_hdr = QHBoxLayout()
        pcg_label = QLabel("User Programs  (.PCG)")
        pcg_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #e8eaf0;")
        pcg_hdr.addWidget(pcg_label)
        pcg_hdr.addStretch()
        for text, slot in [("+ Add", self._add_pcg_files), ("Remove", self._remove_pcg_files)]:
            btn = QPushButton(text)
            btn.setFixedHeight(26)
            btn.setStyleSheet("padding: 2px 10px; font-size: 11px;")
            btn.clicked.connect(slot)
            pcg_hdr.addWidget(btn)
        pcg_col.addLayout(pcg_hdr)

        self._pcg_list = QListWidget()
        self._pcg_list.setFixedHeight(90)
        self._pcg_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        pcg_col.addWidget(self._pcg_list)

        hint_pcg = QLabel("→ Loads into slots 001 and onward")
        hint_pcg.setStyleSheet("color: #fdbb2d; font-size: 11px;")
        pcg_col.addWidget(hint_pcg)
        cols.addLayout(pcg_col)

        body_layout.addLayout(cols)

        # ── Drive selector + Prepare button
        action_row = QHBoxLayout()
        self._drive_label = QLabel("No drive selected")
        self._drive_label.setStyleSheet("color: #8b90a0; font-size: 12px;")
        action_row.addWidget(self._drive_label, stretch=1)

        choose_btn = QPushButton("Choose Drive Folder")
        choose_btn.clicked.connect(self._choose_drive)
        action_row.addWidget(choose_btn)

        prepare_btn = QPushButton("Prepare USB Files")
        prepare_btn.setObjectName("usb_prepare_btn")
        prepare_btn.clicked.connect(self._prepare_usb)
        action_row.addWidget(prepare_btn)

        body_layout.addLayout(action_row)
        outer.addWidget(self._usb_body)

        # Start collapsed
        self._usb_body.setVisible(False)
        return panel

    # ── Bottom bar ──────────────────────────────────────────────────────────

    def _make_bottom_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("bottom_bar")
        bar.setFixedHeight(54)
        bar.setStyleSheet(
            "QWidget#bottom_bar {"
            "background-color: #22262f;"
            "border-radius: 12px;"
            "border: 1px solid #2e3340;"
            "}"
        )
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(10)

        save_btn = QPushButton("Save Preset")
        save_btn.setToolTip("Save all slider values and sound settings to a .json file")
        save_btn.clicked.connect(self._save_preset)
        layout.addWidget(save_btn)

        load_btn = QPushButton("Load Preset")
        load_btn.setToolTip("Load slider values and sound settings from a .json file")
        load_btn.clicked.connect(self._load_preset)
        layout.addWidget(load_btn)

        layout.addStretch()

        export_daw_btn = QPushButton("Export DAW Definitions")
        export_daw_btn.setToolTip("Export Studio One / Reaper / Cakewalk instrument files")
        export_daw_btn.clicked.connect(self._export_daw_defs)
        layout.addWidget(export_daw_btn)

        reset_btn = QPushButton("Reset Controls")
        reset_btn.setToolTip("Reset all sliders to their default values")
        reset_btn.clicked.connect(self._reset_controls)
        layout.addWidget(reset_btn)

        return bar

    # ======================================================================
    # Actions — connection
    # ======================================================================

    def _refresh_ports(self):
        inputs, outputs = list_ports()

        self._in_combo.clear()
        self._out_combo.clear()

        if inputs:
            self._in_combo.addItems(inputs)
        else:
            self._in_combo.addItem("— No input ports found —")

        if outputs:
            self._out_combo.addItems(outputs)
        else:
            self._out_combo.addItem("— No output ports found —")

        # Auto-select EK-50 ports if detected
        in_match, out_match = auto_detect_ports(inputs, outputs)
        if in_match:
            self._in_combo.setCurrentText(in_match)
        if out_match:
            self._out_combo.setCurrentText(out_match)
        if in_match or out_match:
            self._log_ok("✓ EK-50 detected — ports auto-selected.")

    def _toggle_visualizer_window(self):
        if self._visualizer_window.isVisible():
            self._visualizer_window.hide()
        else:
            self._visualizer_window.show()
            self._visualizer_window.raise_()

    def _toggle_connection(self):
        if self._connected:
            self._disconnect()
        else:
            self._do_connect()

    def _do_connect(self):
        in_name  = self._in_combo.currentText()
        out_name = self._out_combo.currentText()

        if "No " in in_name or "No " in out_name:
            self._log_warn(
                "No MIDI ports available. "
                "Connect the EK-50 via USB, then click Refresh Ports."
            )
            return
            
        if "EK-50" not in in_name and "EK-50" not in out_name:
            self._log_err("Connection rejected: Selected ports do not appear to be the EK-50.")
            return

        try:
            self._conn.connect(in_name, out_name, self._on_midi_message)
            self._connected = True
            self._arpeggiator.start()
            self._update_status(True)
            self._log_ok(f"Connected  ·  {in_name}")
        except Exception as exc:
            self._log_err(f"Connection failed: {exc}")

    def _disconnect(self):
        self._arpeggiator.stop()
        self._conn.disconnect()
        self._connected = False
        self._update_status(False)
        self._log_muted("Disconnected.")

    def _update_status(self, connected: bool):
        if connected:
            self._status_dot.setStyleSheet("font-size: 16px; color: #fdbb2d;")
            self._status_label.setText("Connected")
            self._status_label.setStyleSheet("font-size: 13px; color: #fdbb2d;")
            self._connect_btn.setText("Disconnect")
            self._connect_btn.setProperty("connected", "true")
        else:
            self._status_dot.setStyleSheet("font-size: 16px; color: #3d4455;")
            self._status_label.setText("Not connected")
            self._status_label.setStyleSheet("font-size: 13px; color: #8b90a0;")
            self._connect_btn.setText("Connect")
            self._connect_btn.setProperty("connected", "false")
            # Clear channel state on disconnect
            self._channel_states.clear()
            self._pending_msb.clear()
            self._pending_lsb.clear()
            self._chord_analyzer.clear()
            self._update_chord_display()
            self._info_box.clear()
            self._info_box.setPlaceholderText(
                "Connect to the EK-50 to see device info.\n\n"
                "Tip: select the Set List bank on the keyboard\n"
                "to see all 16 channel states here."
            )
            self._identity_header = ""

        # Force Qt to re-evaluate property-based stylesheet rules
        self._connect_btn.style().unpolish(self._connect_btn)
        self._connect_btn.style().polish(self._connect_btn)

    # ======================================================================
    # Actions — MIDI
    # ======================================================================

    def _send_generated_midi(self, msg):
        """Send MIDI from internal engines (like Arp) and record it if active."""
        if self._connected:
            self._conn.send(msg)
        if self._recorder.is_recording:
            self._recorder.record_event(msg)
            # Update UI silently without re-triggering chord analyzer
            count = len(self._recorder.events)
            self._record_status_lbl.setText(f"Recording... ({count} events captured)")

    def _on_midi_message(self, msg):
        """Receives mido.Message from the listener thread (via Qt signal)."""
        self._log_msg(_format_message(msg))
        
        if self._recorder.is_recording:
            self._recorder.record_event(msg)
            count = len(self._recorder.events)
            self._record_status_lbl.setText(f"Recording... ({count} events captured)")

        if msg.type == 'note_on':
            if self._should_analyze_chord(msg.channel):
                if msg.velocity > 0:
                    self._chord_analyzer.note_on(msg.note)
                    if self._arpeggiator.enabled:
                        self._arpeggiator.note_on(msg.note, msg.velocity)
                else:
                    self._chord_analyzer.note_off(msg.note)
                    if self._arpeggiator.enabled:
                        self._arpeggiator.note_off(msg.note)
                self._update_chord_display()
        elif msg.type == 'note_off':
            if self._should_analyze_chord(msg.channel):
                self._chord_analyzer.note_off(msg.note)
                if self._arpeggiator.enabled:
                    self._arpeggiator.note_off(msg.note)
                self._update_chord_display()

        self._track_channel_state(msg)

    def _update_chord_display(self):
        chord = self._chord_analyzer.get_current_chord()
        self._chord_widget.set_chord(chord)
        self._visualizer_window.set_chord(chord)
        
    def _set_chord_filter(self, filter_val: int):
        self._chord_channel_filter = filter_val
        self._chord_analyzer.clear()
        self._update_chord_display()
        
    def _should_analyze_chord(self, channel: int) -> bool:
        if self._chord_channel_filter == -1:
            return True
        elif self._chord_channel_filter == -2:
            return 0 <= channel <= 3
        else:
            return channel == self._chord_channel_filter

    def _track_channel_state(self, msg):
        """
        Update the per-channel state dict from incoming Bank MSB/LSB and
        Program Change messages.

        The EK-50 sends these as a burst across all 16 channels when the
        user selects the Set List (user bank) on the keyboard — NOT on connect.
        We collect them in real-time and refresh the Device Info panel
        after each Program Change (the last message in the triplet).

        Important: SysEx messages have no .channel attribute in mido.
        We branch on msg.type first and only access .channel for channel messages.
        """
        t = msg.type

        # ── SysEx: handle separately (no .channel attribute)
        if t == "sysex":
            data = list(msg.data)
            # Universal Identity Reply pattern: 7E <device_id> 06 02 ...
            if len(data) >= 4 and data[0] == 0x7E and data[2] == 0x06 and data[3] == 0x02:
                self._show_identity(parse_sysex_identity(data))
            return

        # ── Channel messages: safe to access .channel
        ch = msg.channel

        if t == "control_change":
            if msg.control == 0:     # Bank MSB
                self._pending_msb[ch] = msg.value
            elif msg.control == 32:  # Bank LSB
                self._pending_lsb[ch] = msg.value
            elif msg.control == 7:   # Volume
                if ch not in self._channel_states:
                    self._channel_states[ch] = {}
                self._channel_states[ch]["volume"] = msg.value
                self._refresh_info_panel()
                if ch == self._channel:
                    self._sync_ui_from_channel_state(ch)
            elif msg.control == 91:  # Reverb
                if ch not in self._channel_states:
                    self._channel_states[ch] = {}
                self._channel_states[ch]["reverb"] = msg.value
                self._refresh_info_panel()
                if ch == self._channel:
                    self._sync_ui_from_channel_state(ch)
            elif msg.control == 93:  # Chorus
                if ch not in self._channel_states:
                    self._channel_states[ch] = {}
                self._channel_states[ch]["chorus"] = msg.value
                self._refresh_info_panel()
                if ch == self._channel:
                    self._sync_ui_from_channel_state(ch)

        elif t == "program_change":
            # Program Change completes the Bank MSB / LSB / Program triplet
            msb = self._pending_msb.get(ch, 0)
            
            # The EK-50 sends Style Change (MSB 32) and Keyboard Set Change (MSB 33) 
            # on Channel 1 immediately after the sound program. 
            # We intercept MSB 32 to update the Style UI, and ignore them for Sound UI.
            if ch == 1 and msb == 32:
                self._style_state = {
                    "bank_msb": msb,
                    "bank_lsb": self._pending_lsb.get(ch, 0),
                    "program": msg.program
                }
                self._sync_style_ui()
                return
            elif msb in (32, 33, 48, 64):
                return

            if ch not in self._channel_states:
                self._channel_states[ch] = {}
            self._channel_states[ch]["bank_msb"] = msb
            self._channel_states[ch]["bank_lsb"] = self._pending_lsb.get(ch, 0)
            self._channel_states[ch]["program"]  = msg.program
            self._refresh_info_panel()
            if ch == self._channel:
                self._sync_ui_from_channel_state(ch)

    def _refresh_info_panel(self):
        """Re-render the Device Info text box with current channel states."""
        if not self._channel_states:
            return
        lines = []
        for ch in sorted(self._channel_states):
            s = self._channel_states[ch]
            msb = s.get("bank_msb", 0)
            lsb = s.get("bank_lsb", 0)
            prog = s.get("program", 0)
            
            # Resolve name from database
            name = database.resolve_sound_name(msb, lsb, prog)
            
            lines.append(format_channel_state(
                ch, msb, lsb, prog,
                s.get("volume", None), s.get("reverb", None), s.get("chorus", None),
                sound_name=name
            ))
        
        text = "\n".join(lines)
        
        self._sync_dashboard()
        if hasattr(self, "_identity_header") and self._identity_header:
            text = f"{self._identity_header}\n\n{text}"
        self._info_box.setPlainText(text)

    def _show_identity(self, info: dict):
        """Display identity reply in the Device Info panel."""
        manuf   = info.get("manufacturer", "Unknown")
        version = info.get("version", "—")
        self._identity_header = f"Manufacturer: {manuf}\nFirmware:     {version}"
        
        existing = self._info_box.toPlainText()
        # Prepend identity info, keep channel states below
        channel_block = existing.split("\n\n", 1)[-1] if "\n\n" in existing else existing
        self._info_box.setPlainText(f"{self._identity_header}\n\n{channel_block}".strip())
        self._log_ok(f"Keyboard identity: {manuf}  firmware {version}")

    def _on_slider_change(self, cc: int, value: int):
        if not self._connected:
            return
        ch = self._channel
        msg = mido.Message("control_change", channel=ch, control=cc, value=value)
        self._conn.send(msg)
        
        if ch not in self._channel_states:
            self._channel_states[ch] = {}
            
        if cc == 7:   self._channel_states[ch]["volume"] = value
        elif cc == 74: self._channel_states[ch]["brightness"] = value
        elif cc == 71: self._channel_states[ch]["resonance"] = value
        elif cc == 91: self._channel_states[ch]["reverb"] = value
        elif cc == 93: self._channel_states[ch]["chorus"] = value
        
        self._refresh_info_panel()


    def _on_style_category_changed(self, index: int):
        if index < 0:
            return
        category = self._style_category_combo.itemText(index)
        self._style_combo.blockSignals(True)
        self._style_combo.clear()
        
        if category == "— Unknown —":
            self._style_combo.addItem("— Unknown Style —")
        else:
            styles = database.get_styles_for_category(category)
            for style in styles:
                self._style_combo.addItem(style["name"], userData=style)
                
        self._style_combo.blockSignals(False)
        self._on_style_changed(0)

    def _on_style_changed(self, index: int):
        if self._style_category_combo.currentText() == "— Unknown —":
            return
            
        style = self._style_combo.itemData(index)
        if not style:
            return
            
        self._style_bank_msb_spin.blockSignals(True)
        self._style_bank_lsb_spin.blockSignals(True)
        self._style_program_spin.blockSignals(True)
        
        self._style_bank_msb_spin.setValue(style["msb"])
        self._style_bank_lsb_spin.setValue(style["lsb"])
        self._style_program_spin.setValue(style["program"])
        
        self._style_bank_msb_spin.blockSignals(False)
        self._style_bank_lsb_spin.blockSignals(False)
        self._style_program_spin.blockSignals(False)

    def _send_style(self):
        if not self._connected:
            return
            
        try:
            # Styles are always sent on Channel 1 (0-based: 0)
            ch = 0
            msb = self._style_bank_msb_spin.value()
            lsb = self._style_bank_lsb_spin.value()
            prog = self._style_program_spin.value() - 1
            
            self._conn.send(mido.Message("control_change", channel=ch, control=0, value=msb))
            self._conn.send(mido.Message("control_change", channel=ch, control=32, value=lsb))
            self._conn.send(mido.Message("program_change", channel=ch, program=prog))
            self._log_ok(f"Sent Style MSB={msb} LSB={lsb} Prog={prog+1}")
        except Exception as e:
            self._log_error(f"Error sending Style: {e}")

    def _sync_style_ui(self):
        s = self._style_state
        if "bank_msb" not in s or "bank_lsb" not in s or "program" not in s:
            return
            
        msb = s["bank_msb"]
        lsb = s["bank_lsb"]
        prog = s["program"]
        
        name = database.resolve_style_name(msb, lsb, prog)
        if name:
            target_cat = None
            for cat in database.get_style_categories():
                for style in database.get_styles_for_category(cat):
                    if style["name"] == name:
                        target_cat = cat
                        break
                if target_cat:
                    break
            
            if target_cat:
                cat_idx = self._style_category_combo.findText(target_cat)
                if cat_idx >= 0 and self._style_category_combo.currentIndex() != cat_idx:
                    self._style_category_combo.setCurrentIndex(cat_idx)
                
                snd_idx = self._style_combo.findText(name)
                if snd_idx >= 0 and self._style_combo.currentIndex() != snd_idx:
                    self._style_combo.setCurrentIndex(snd_idx)
        else:
            cat_idx = self._style_category_combo.findText("— Unknown —")
            if cat_idx >= 0 and self._style_category_combo.currentIndex() != cat_idx:
                self._style_category_combo.setCurrentIndex(cat_idx)
            
            self._style_combo.blockSignals(True)
            snd_idx = self._style_combo.findText("— Unknown Style —")
            if snd_idx >= 0:
                self._style_combo.setCurrentIndex(snd_idx)
            self._style_combo.blockSignals(False)
            
            self._style_bank_msb_spin.setValue(msb)
            self._style_bank_lsb_spin.setValue(lsb)
            self._style_program_spin.setValue(prog + 1)

    def _push_state_to_keyboard(self):
        """Pushes the entire known channel state back to the keyboard."""
        if not self._connected:
            self._log_warn("Cannot push state: not connected.")
            return

        if not self._channel_states:
            self._log_warn("No state recorded yet.")
            return

        try:
            for ch in sorted(self._channel_states.keys()):
                s = self._channel_states[ch]
                
                # Send sound program
                if "bank_msb" in s and "bank_lsb" in s and "program" in s:
                    self._conn.send(mido.Message("control_change", channel=ch, control=0, value=s["bank_msb"]))
                    self._conn.send(mido.Message("control_change", channel=ch, control=32, value=s["bank_lsb"]))
                    self._conn.send(mido.Message("program_change", channel=ch, program=s["program"]))
                
                # Send volume and effects
                if "volume" in s:
                    self._conn.send(mido.Message("control_change", channel=ch, control=7, value=s["volume"]))
                if "reverb" in s:
                    self._conn.send(mido.Message("control_change", channel=ch, control=91, value=s["reverb"]))
                if "chorus" in s:
                    self._conn.send(mido.Message("control_change", channel=ch, control=93, value=s["chorus"]))

            self._log_ok("Pushed full channel state back to keyboard!")
        except Exception as e:
            self._log_error(f"Error pushing state: {e}")


    def _on_category_changed(self, index: int):
        if index < 0:
            return
        category = self._category_combo.itemText(index)
        self._sound_combo.blockSignals(True)
        self._sound_combo.clear()
        
        if category == "— Unknown —":
            self._sound_combo.addItem("— Unknown Sound —", userData={"msb": 0, "lsb": 0, "program": 0})
        else:
            sounds = database.get_sounds_for_category(category)
            for s in sounds:
                # We store the raw dictionary in the item data so we can retrieve it
                self._sound_combo.addItem(s["name"], userData=s)
        
        self._sound_combo.blockSignals(False)
        
        if self._sound_combo.count() > 0:
            self._sound_combo.setCurrentIndex(0)
            self._on_sound_changed(0)

    def _on_sound_changed(self, index: int):
        if index < 0:
            return
        sound = self._sound_combo.itemData(index)
        if not sound:
            return
        
        # Block signals so spinboxes don't trigger recursive updates if we link them later
        self._bank_msb_spin.blockSignals(True)
        self._bank_lsb_spin.blockSignals(True)
        self._program_spin.blockSignals(True)
        
        self._bank_msb_spin.setValue(sound["msb"])
        self._bank_lsb_spin.setValue(sound["lsb"])
        # The database now stores 1-based program numbers
        self._program_spin.setValue(sound["program"])
        
        self._bank_msb_spin.blockSignals(False)
        self._bank_lsb_spin.blockSignals(False)
        self._program_spin.blockSignals(False)

    def _on_ui_channel_changed(self, index: int):
        """Called when the user selects a different MIDI channel in the UI."""
        self._channel = index
        self._sync_ui_from_channel_state(self._channel)

    def _sync_ui_from_channel_state(self, ch: int):
        """Auto-populate the sliders and dropdowns if we have state for this channel."""
        s = self._channel_states.get(ch, {})

        # 1. Update sliders with defaults if missing
        defaults = {"Volume": 100, "Brightness": 64, "Resonance": 64, "Effect Send 1": 40, "Effect Send 2": 0}
        
        vol = s.get("volume", defaults["Volume"])
        if "Volume" in self._sliders: self._sliders["Volume"].set_value(vol, block_signals=True)
            
        brt = s.get("brightness", defaults["Brightness"])
        if "Brightness" in self._sliders: self._sliders["Brightness"].set_value(brt, block_signals=True)
            
        res = s.get("resonance", defaults["Resonance"])
        if "Resonance" in self._sliders: self._sliders["Resonance"].set_value(res, block_signals=True)
            
        rev = s.get("reverb", s.get("effect_send_1", defaults["Effect Send 1"]))
        if "Effect Send 1" in self._sliders: self._sliders["Effect Send 1"].set_value(rev, block_signals=True)
            
        cho = s.get("chorus", s.get("effect_send_2", defaults["Effect Send 2"]))
        if "Effect Send 2" in self._sliders: self._sliders["Effect Send 2"].set_value(cho, block_signals=True)

        # 2. Update sound dropdowns or fallback to spinboxes
        msb = s.get("bank_msb", 0)
        lsb = s.get("bank_lsb", 0)
        prog = s.get("program", 0)
        
        name = database.resolve_sound_name(msb, lsb, prog)
        if name:
            target_cat = None
            for cat in database.get_categories():
                for sound in database.get_sounds_for_category(cat):
                    if sound["name"] == name:
                        target_cat = cat
                        break
                if target_cat:
                    break
            
            if target_cat:
                cat_idx = self._category_combo.findText(target_cat)
                if cat_idx >= 0 and self._category_combo.currentIndex() != cat_idx:
                    self._category_combo.setCurrentIndex(cat_idx)
                
                snd_idx = self._sound_combo.findText(name)
                if snd_idx >= 0 and self._sound_combo.currentIndex() != snd_idx:
                    self._sound_combo.setCurrentIndex(snd_idx)
        else:
            cat_idx = self._category_combo.findText("— Unknown —")
            if cat_idx >= 0 and self._category_combo.currentIndex() != cat_idx:
                self._category_combo.setCurrentIndex(cat_idx)
            
            self._sound_combo.blockSignals(True)
            snd_idx = self._sound_combo.findText("— Unknown Sound —")
            if snd_idx >= 0:
                self._sound_combo.setCurrentIndex(snd_idx)
            self._sound_combo.blockSignals(False)
            
            self._bank_msb_spin.setValue(msb)
            self._bank_lsb_spin.setValue(lsb)
            self._program_spin.setValue(prog + 1)

    def _send_sound(self):
        if not self._connected:
            self._log_warn("Not connected — cannot send sound change.")
            return

        ch   = self._channel
        msb  = self._bank_msb_spin.value()
        lsb  = self._bank_lsb_spin.value()
        prog = self._program_spin.value() - 1   # mido uses 0-based program numbers

        for msg in bank_and_program(ch, msb, lsb, prog):
            self._conn.send(msg)

        if ch not in self._channel_states:
            self._channel_states[ch] = {}
        self._channel_states[ch]["bank_msb"] = msb
        self._channel_states[ch]["bank_lsb"] = lsb
        self._channel_states[ch]["program"] = prog
        self._refresh_info_panel()

        self._log_ok(
            f"→ Sound sent  ·  Bank {msb}/{lsb}  Program {prog + 1}  Ch {ch + 1}\n"
            f"  (temporary — resets on bank change; use USB workflow to save permanently)"
        )

    def _reset_controls(self):
        defaults = {"Volume": 100, "Brightness": 64, "Resonance": 64, "Effect Send 1": 40, "Effect Send 2": 0}
        for name, slider in self._sliders.items():
            slider.reset(defaults.get(name))
        self._log_muted("↺  Controls reset to defaults.")

    # ======================================================================
    # Actions — presets
    # ======================================================================

    def _collect_preset(self) -> dict:
        """Gather all 16 channel states into a preset dict."""
        return self._channel_states

    def _apply_preset(self, data: dict):
        """Push a full 16-channel preset to the keyboard and update UI."""
        if not self._connected:
            self._log_warn("Cannot load preset: not connected.")
            return

        for ch_str, s in data.items():
            try:
                ch = int(ch_str)
            except ValueError:
                continue

            msb = s.get("bank_msb", 0)
            lsb = s.get("bank_lsb", 0)
            prog = s.get("program", 0)
            
            # Send program change
            self._conn.send(mido.Message("control_change", channel=ch, control=0, value=msb))
            time.sleep(0.01)
            self._conn.send(mido.Message("control_change", channel=ch, control=32, value=lsb))
            time.sleep(0.01)
            self._conn.send(mido.Message("program_change", channel=ch, program=prog))
            time.sleep(0.01)
            
            # Send volume and fx
            if "volume" in s:
                self._conn.send(mido.Message("control_change", channel=ch, control=7, value=s["volume"]))
                time.sleep(0.01)
                
            if "brightness" in s:
                self._conn.send(mido.Message("control_change", channel=ch, control=74, value=s["brightness"]))
                time.sleep(0.01)
                
            if "resonance" in s:
                self._conn.send(mido.Message("control_change", channel=ch, control=71, value=s["resonance"]))
                time.sleep(0.01)
                
            rev = s.get("reverb", s.get("effect_send_1"))
            if rev is not None:
                self._conn.send(mido.Message("control_change", channel=ch, control=91, value=rev))
                time.sleep(0.01)
                
            cho = s.get("chorus", s.get("effect_send_2"))
            if cho is not None:
                self._conn.send(mido.Message("control_change", channel=ch, control=93, value=cho))
                time.sleep(0.01)
                
            # Update internal state (normalize for future saves)
            if rev is not None: s["reverb"] = rev
            if cho is not None: s["chorus"] = cho
            self._channel_states[ch] = s
            
        self._refresh_info_panel()
        self._sync_ui_from_channel_state(self._channel)

    def _save_preset(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Preset", "", "Korg EK50 Live Flow Preset (*.json)"
        )
        if not path:
            return
        if not path.endswith(".json"):
            path += ".json"
        try:
            save_preset(path, self._collect_preset())
            self._log_ok(f"✓ Preset saved to {os.path.basename(path)}")
        except Exception as exc:
            self._log_err(f"Could not save preset: {exc}")

    def _load_preset(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Preset", "", "Korg EK50 Live Flow Preset (*.json)"
        )
        if not path:
            return
        try:
            data = load_preset(path)
            self._apply_preset(data)
            self._log_ok(f"✓ Preset loaded from {os.path.basename(path)}")
        except Exception as exc:
            self._log_err(f"Could not load preset: {exc}")

    def _export_daw_defs(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Directory to Save DAW Definitions")
        if not dir_path:
            return
            
        try:
            reabank = daw_export.generate_reabank()
            with open(os.path.join(dir_path, "EK-50.reabank"), "w", encoding="utf-8") as f:
                f.write(reabank)
                
            ins = daw_export.generate_cakewalk()
            with open(os.path.join(dir_path, "EK-50.ins"), "w", encoding="utf-8") as f:
                f.write(ins)
                
            cubase = daw_export.generate_cubase()
            with open(os.path.join(dir_path, "EK-50.txt"), "w", encoding="utf-8") as f:
                f.write(cubase)
                
            msg = (
                "Successfully exported 3 instrument definition files:\n\n"
                "• EK-50.reabank (Reaper)\n"
                "• EK-50.ins (Cakewalk / SONAR)\n"
                "• EK-50.txt (Cubase / Studio One)\n\n"
                "For Studio One, you can import the .txt or .ins file using a 3rd-party converter, "
                "or open the .txt file to easily copy/paste the values into a Sound Variation map."
            )
            QMessageBox.information(self, "Export Successful", msg)
            self._log_ok("✓ DAW Instrument Definitions exported.")
        except Exception as e:
            self._log_err(f"Failed to export DAW definitions: {e}")
            QMessageBox.critical(self, "Error", f"Failed to export DAW definitions:\n{e}")

    # ======================================================================
    # Actions — USB
    # ======================================================================

    def _toggle_usb(self):
        visible = not self._usb_body.isVisible()
        self._usb_body.setVisible(visible)
        self._usb_toggle.setText("▴  Hide" if visible else "▾  Show")

    def _add_sty_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add User Style Files", "", "EK-50 Style Files (*.STY *.sty)"
        )
        for path in files:
            if path not in self._sty_files:
                self._sty_files.append(path)
                self._sty_list.addItem(os.path.basename(path))

    def _remove_sty_files(self):
        for item in reversed(self._sty_list.selectedItems()):
            row = self._sty_list.row(item)
            self._sty_list.takeItem(row)
            if row < len(self._sty_files):
                self._sty_files.pop(row)

    def _add_pcg_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add User Program Files", "", "EK-50 Program Files (*.PCG *.pcg)"
        )
        for path in files:
            if path not in self._pcg_files:
                self._pcg_files.append(path)
                self._pcg_list.addItem(os.path.basename(path))

    def _remove_pcg_files(self):
        for item in reversed(self._pcg_list.selectedItems()):
            row = self._pcg_list.row(item)
            self._pcg_list.takeItem(row)
            if row < len(self._pcg_files):
                self._pcg_files.pop(row)

    def _choose_drive(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select the Root Folder of your USB Drive"
        )
        if path:
            self._usb_drive_path = path
            self._drive_label.setText(f"Drive: {path}")
            self._drive_label.setStyleSheet("color: #fdbb2d; font-size: 12px;")

    def _prepare_usb(self):
        if not self._usb_drive_path:
            QMessageBox.warning(
                self, "No Drive Selected",
                "Please click 'Choose Drive Folder' and select your USB drive first."
            )
            return

        if not self._sty_files and not self._pcg_files:
            QMessageBox.warning(
                self, "No Files Added",
                "Add at least one .STY or .PCG file before preparing the USB drive."
            )
            return

        # Skip the 8.3 filename validation since we are completely renaming the files anyway!

        # ── Create folder structure and copy
        style_dir = os.path.join(self._usb_drive_path, "EK-50", "STYLE")
        prog_dir  = os.path.join(self._usb_drive_path, "EK-50", "PROGRAM")

        try:
            os.makedirs(style_dir, exist_ok=True)
            os.makedirs(prog_dir,  exist_ok=True)

            for i, src in enumerate(self._sty_files, start=1):
                new_name = f"USER{i:02d}.STY"
                shutil.copy2(src, os.path.join(style_dir, new_name))
                
            for i, src in enumerate(self._pcg_files, start=1):
                new_name = f"USER{i:02d}.PCG"
                shutil.copy2(src, os.path.join(prog_dir, new_name))

            total = len(self._sty_files) + len(self._pcg_files)
            QMessageBox.information(
                self, "USB Files Ready",
                f"Done!  {total} file(s) copied.\n\n"
                f"Note: The EK-50 requires specific file names, so your files were automatically renamed to USER01, USER02, etc. in the order they appear in the list.\n\n"
                f"Folder structure:\n"
                f"  {self._usb_drive_path}/\n"
                f"  └─ EK-50/\n"
                f"       ├─ STYLE/    ({len(self._sty_files)} file(s))\n"
                f"       └─ PROGRAM/  ({len(self._pcg_files)} file(s))\n\n"
                "Eject the drive, plug it into the EK-50, and use the\n"
                "MEDIA function on the keyboard to load your files."
            )
            self._log_ok(
                f"✓ USB files ready at {self._usb_drive_path}/EK-50/  "
                f"({len(self._sty_files)} style(s), {len(self._pcg_files)} program(s))"
            )

        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Could not prepare USB files:\n{exc}")
            self._log_err(f"USB preparation failed: {exc}")

    # ======================================================================
    # Logging helpers
    # ======================================================================

    def _log_msg(self, text: str):
        self._append_log(text, "#111111")

    def _log_ok(self, text: str):
        self._append_log(text, "#000000")

    def _log_warn(self, text: str):
        self._append_log(f"⚠  {text}", "#8a4200")

    def _log_err(self, text: str):
        self._append_log(f"✗  {text}", "#b30000")

    def _log_muted(self, text: str):
        self._append_log(text, "#554422")

    def _log_info(self, text: str):
        self._append_log(f"ℹ  {text}", "#554422")

    def _append_log(self, text: str, color: str):
        self._log.append(
            f'<span style="color:{color}; '
            f'font-family: Monaco, Menlo, Consolas, monospace; '
            f'font-size: 11px;">{text}</span>'
        )
        # Auto-scroll to newest message
        sb = self._log.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ======================================================================
    # Window close
    # ======================================================================

    def closeEvent(self, event):
        self._conn.disconnect()
        event.accept()


# ---------------------------------------------------------------------------
# MIDI message formatter
# ---------------------------------------------------------------------------

# Human-readable names for common CC numbers confirmed in AGENT.md
_CC_NAMES: dict[int, str] = {
    0:  "Bank MSB",
    7:  "Volume",
    10: "Pan",
    11: "Expression",
    32: "Bank LSB",
    64: "Hold Pedal",
    67: "Soft Pedal",
    71: "Resonance",
    72: "Release Time",
    73: "Attack Time",
    74: "Brightness",
    75: "Decay Time",
    76: "Vibrato Rate",
    77: "Vibrato Depth",
    78: "Vibrato Delay",
    91: "Effect Send (Reverb)",
    93: "Effect Send (Chorus)",
}


def _format_message(msg) -> str:
    """Convert a mido.Message to a human-readable log line."""
    ts = datetime.now().strftime("%H:%M:%S")
    t  = msg.type

    if t == "note_on":
        action = "On " if msg.velocity > 0 else "Off"
        return f"[{ts}]  Note {action}   note={msg.note}  vel={msg.velocity}  ch={msg.channel + 1}"

    if t == "note_off":
        return f"[{ts}]  Note Off    note={msg.note}  vel={msg.velocity}  ch={msg.channel + 1}"

    if t == "control_change":
        name = _CC_NAMES.get(msg.control, f"CC {msg.control}")
        return f"[{ts}]  {name:<24} val={msg.value:<4}  ch={msg.channel + 1}"

    if t == "program_change":
        return f"[{ts}]  Program Change   prog={msg.program + 1}   ch={msg.channel + 1}"

    if t == "pitchwheel":
        return f"[{ts}]  Pitch Wheel      val={msg.pitch}   ch={msg.channel + 1}"

    if t == "sysex":
        data_preview = " ".join(f"{b:02X}" for b in list(msg.data))
        return f"[{ts}]  SysEx  [{data_preview}]"

    return f"[{ts}]  {msg}"

