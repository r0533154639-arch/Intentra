APP_STYLESHEET = """
QMainWindow, QDialog {
    background: #f3f6fb;
    color: #17243b;
    font-family: "Segoe UI";
    font-size: 10pt;
}
QWidget#pageContent {
    background: #f3f6fb;
}
QFrame#card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
}
QFrame#controlCard {
    background: #14243b;
    border: 1px solid #14243b;
    border-radius: 16px;
}
QLabel {
    color: #26364f;
}
QLabel#brandMark {
    background: #2463eb;
    border-radius: 12px;
    color: #ffffff;
    font-size: 18pt;
    font-weight: 700;
}
QLabel#pageTitle {
    color: #17243b;
    font-size: 21pt;
    font-weight: 700;
}
QLabel#pageSubtitle {
    color: #718096;
    font-size: 10pt;
}
QLabel#sectionTitle {
    color: #1d2b42;
    font-size: 12pt;
    font-weight: 650;
}
QLabel#controlTitle {
    color: #ffffff;
    font-size: 14pt;
    font-weight: 700;
}
QLabel#controlDescription {
    color: #c4cfdf;
}
QLabel#rowTitle {
    color: #273750;
    font-weight: 600;
}
QLabel#rowCaption {
    color: #8290a4;
    font-size: 9pt;
}
QLabel#statusBadge {
    background: #edf1f7;
    border: 1px solid #e1e7f0;
    border-radius: 10px;
    color: #5d6b80;
    font-size: 9pt;
    font-weight: 600;
    padding: 5px 9px;
}
QLabel#statusBadge[tone="positive"] {
    background: #e9f8f0;
    border-color: #c9eed9;
    color: #18764b;
}
QLabel#statusBadge[tone="warning"] {
    background: #fff5df;
    border-color: #f3e3b8;
    color: #8d5b08;
}
QLabel#statusBadge[tone="negative"] {
    background: #fff0ef;
    border-color: #f4d2cf;
    color: #a23b35;
}
QLabel#statusBadge[tone="accent"] {
    background: #eaf1ff;
    border-color: #d3e0ff;
    color: #2857b7;
}
QLabel#messageBanner {
    background: #fff0ef;
    border: 1px solid #f4d2cf;
    border-radius: 10px;
    color: #9c302a;
    padding: 10px 12px;
}
QLabel#pairingCode {
    color: #1d4ed8;
    font-family: "Consolas";
    font-size: 20pt;
    font-weight: 700;
    letter-spacing: 3px;
}
QPushButton {
    background: #edf2f8;
    border: 1px solid #dfe6ef;
    border-radius: 9px;
    color: #293a54;
    font-weight: 600;
    min-height: 38px;
    padding: 0 15px;
}
QPushButton:hover {
    background: #e3eaf4;
    border-color: #cbd6e5;
}
QPushButton:pressed {
    background: #d8e2ef;
}
QPushButton:disabled {
    background: #f1f3f6;
    border-color: #e7eaf0;
    color: #a0a9b7;
}
QPushButton#primaryButton {
    background: #2463eb;
    border-color: #2463eb;
    color: #ffffff;
}
QPushButton#primaryButton:hover {
    background: #1e55d0;
    border-color: #1e55d0;
}
QPushButton#primaryButton:pressed {
    background: #1948b4;
}
QPushButton#controlButton {
    background: #ffffff;
    border-color: #ffffff;
    color: #17243b;
}
QPushButton#controlButton:hover {
    background: #e9eff8;
    border-color: #e9eff8;
}
QPushButton#controlButton:disabled {
    background: #526179;
    border-color: #526179;
    color: #c7d0de;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: #f3f6fb;
}
QLabel#formKey {
    color: #718096;
}
QLabel#formValue {
    color: #22334d;
    font-weight: 600;
}
"""
