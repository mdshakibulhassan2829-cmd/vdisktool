"""Dark/light Qt stylesheet and format colours."""

from __future__ import annotations

BG = "#12141A"
BG_ALT = "#191C24"
CARD = "#1E2230"
BORDER = "#2C3242"
TEXT = "#E7EAF2"
MUTED = "#8B94A8"
ACCENT = "#6E8BFF"
ACCENT_DIM = "#3E4C7A"
SUCCESS = "#4ADE80"
DANGER = "#F26D6D"
WARNING = "#F2C14E"

FORMAT_COLORS = {
    "qcow2": "#A78BFA",
    "vmdk": "#60A5FA",
    "vdi": "#4ADE80",
    "vhdx": "#38BDF8",
    "vpc": "#FBBF24",
    "raw": "#94A3B8",
    "qcow": "#C084FC",
    "dmg": "#F472B6",
    "luks": "#F87171",
}


def format_color(fmt: str) -> str:
    return FORMAT_COLORS.get(fmt, MUTED)


def apply_palette(app) -> None:
    """A dark QPalette; QSS alone does not recolour every widget role."""
    from PySide6.QtGui import QColor, QPalette

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(BG))
    palette.setColor(QPalette.WindowText, QColor(TEXT))
    palette.setColor(QPalette.Base, QColor(BG_ALT))
    palette.setColor(QPalette.AlternateBase, QColor(CARD))
    palette.setColor(QPalette.Text, QColor(TEXT))
    palette.setColor(QPalette.Button, QColor(BG_ALT))
    palette.setColor(QPalette.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ToolTipBase, QColor(CARD))
    palette.setColor(QPalette.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.HighlightedText, QColor("#0B0D12"))
    palette.setColor(QPalette.PlaceholderText, QColor(MUTED))
    palette.setColor(QPalette.Link, QColor(ACCENT))
    app.setPalette(palette)


def stylesheet() -> str:
    return f"""
    QWidget {{
        background: {BG};
        color: {TEXT};
        font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
        font-size: 10.5pt;
    }}
    QMainWindow, QDialog {{ background: {BG}; }}

    QLabel#Title {{
        font-size: 19pt;
        font-weight: 700;
        color: {TEXT};
    }}
    QLabel#Subtitle {{ color: {MUTED}; font-size: 9.5pt; }}
    QLabel#SectionLabel {{
        color: {MUTED};
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QLabel#Badge {{
        border-radius: 9px;
        padding: 3px 10px;
        font-weight: 700;
        font-size: 9pt;
    }}
    QLabel#Muted {{ color: {MUTED}; }}
    QLabel#Warning {{ color: {WARNING}; }}
    QLabel#Danger {{ color: {DANGER}; }}

    QFrame#Card {{
        background: {CARD};
        border: 1px solid {BORDER};
        border-radius: 14px;
    }}
    QFrame#DropZone {{
        background: {BG_ALT};
        border: 2px dashed {BORDER};
        border-radius: 14px;
    }}
    QFrame#DropZone[dragging="true"] {{
        border: 2px dashed {ACCENT};
        background: {CARD};
    }}

    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{
        background: {BG_ALT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 6px 10px;
        color: {TEXT};
        selection-background-color: {ACCENT};
        selection-color: #0B0D12;
    }}
    QComboBox {{ min-width: 120px; min-height: 24px; padding: 4px 10px; }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
        border: 1px solid {ACCENT};
    }}
    QLineEdit:disabled {{ color: {MUTED}; }}

    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background: {CARD};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 8px;
        selection-background-color: {ACCENT_DIM};
        selection-color: {TEXT};
        padding: 4px;
    }}

    QPushButton {{
        background: {BG_ALT};
        border: 1px solid {BORDER};
        border-radius: 9px;
        padding: 8px 16px;
        font-weight: 600;
    }}
    QPushButton:hover {{ background: {CARD}; border-color: {ACCENT_DIM}; }}
    QPushButton:pressed {{ background: {BORDER}; }}
    QPushButton:disabled {{ color: {MUTED}; border-color: {BORDER}; }}

    QPushButton#Primary {{
        background: {ACCENT};
        border: none;
        color: #0B0D12;
        font-weight: 700;
        padding: 10px 22px;
    }}
    QPushButton#Primary:hover {{ background: #8AA1FF; }}
    QPushButton#Primary:disabled {{ background: {ACCENT_DIM}; color: {MUTED}; }}

    QPushButton#Danger {{ background: transparent; border: 1px solid {DANGER}; color: {DANGER}; }}
    QPushButton#Danger:hover {{ background: rgba(242,109,109,0.12); }}

    QProgressBar {{
        background: {BG_ALT};
        border: 1px solid {BORDER};
        border-radius: 7px;
        height: 14px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        border-radius: 6px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {ACCENT}, stop:1 #9C7BFF);
    }}

    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 17px; height: 17px;
        border: 1px solid {BORDER};
        border-radius: 5px;
        background: {BG_ALT};
    }}
    QCheckBox::indicator:checked {{
        background: {ACCENT};
        border-color: {ACCENT};
    }}

    QGroupBox {{
        border: 1px solid {BORDER};
        border-radius: 10px;
        margin-top: 14px;
        padding: 14px 12px 10px 12px;
        font-weight: 600;
        color: {MUTED};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }}

    QPlainTextEdit#Log {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 9pt;
        color: #CBD3E6;
    }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 24px; }}
    QScrollBar::handle:vertical:hover {{ background: {ACCENT_DIM}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 24px; }}

    QStatusBar {{ background: {BG_ALT}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
    QToolTip {{
        background: {CARD};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 6px;
        padding: 5px;
    }}
    """
