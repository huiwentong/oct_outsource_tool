from __future__ import annotations

from PySide6.QtWidgets import QWidget


def repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


STYLESHEET = """
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI";
    font-size: 13px;
    color: #17221e;
}

QMainWindow, QWidget#appRoot {
    background: #f3f5f1;
}

QWidget#topBar {
    background: rgba(250, 251, 249, 246);
    border-bottom: 1px solid #d8dfd8;
}

QLabel#brandTitle {
    color: #17221e;
    font-size: 14px;
    font-weight: 700;
}

QLabel#brandSubtitle {
    color: #6d7872;
    font-size: 10px;
}

QLabel#brandMark {
    min-width: 38px;
    max-width: 38px;
    min-height: 38px;
    max-height: 38px;
    border-radius: 11px;
    background: #216b5d;
    color: white;
    font-size: 17px;
    font-weight: 700;
    qproperty-alignment: AlignCenter;
}

QLabel#sessionStatus {
    color: #6d7872;
    font-size: 11px;
}

QLabel#sessionStatus[status="success"] {
    color: #216b5d;
}

QLabel#sessionStatus[status="error"] {
    color: #a33d33;
}

QWidget#progressArea {
    background: transparent;
}

QLabel#stepCircle {
    min-width: 25px;
    max-width: 25px;
    min-height: 25px;
    max-height: 25px;
    border: 1px solid #d0d8d1;
    border-radius: 13px;
    background: #f3f5f1;
    color: #8b958f;
    font-size: 10px;
    font-weight: 700;
    qproperty-alignment: AlignCenter;
}

QLabel#stepCircle[state="active"] {
    border-color: #216b5d;
    background: #216b5d;
    color: white;
}

QLabel#stepCircle[state="complete"] {
    border-color: #b9d4ca;
    background: #e9f3ef;
    color: #216b5d;
}

QLabel#stepLabel {
    color: #8b958f;
    font-size: 11px;
    font-weight: 600;
}

QLabel#stepLabel[state="active"] {
    color: #17221e;
}

QLabel#stepLabel[state="complete"] {
    color: #216b5d;
}

QFrame#stepLine {
    min-height: 1px;
    max-height: 1px;
    background: #d7ded8;
}

QFrame#stepLine[state="complete"] {
    background: #a8c8bc;
}

QFrame#pageCard {
    border: 1px solid #d8dfd9;
    border-radius: 24px;
    background: white;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollArea > QWidget > QWidget {
    background: transparent;
}

QWidget#pageContent {
    background: transparent;
}

QLabel#eyebrow {
    color: #216b5d;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1.4px;
}

QLabel#pageTitle {
    color: #17221e;
    font-size: 30px;
    font-weight: 650;
    letter-spacing: -0.7px;
}

QLabel#pageDescription {
    color: #68736d;
    font-size: 12px;
}

QLabel#fieldLabel {
    color: #34413a;
    font-size: 11px;
    font-weight: 600;
}

QLabel#fieldHint {
    color: #87918b;
    font-size: 9px;
}

QLabel#fieldHint[tone="warning"] {
    color: #8a6226;
}

QLineEdit, QComboBox, QTextEdit, QSpinBox#optionInteger {
    border: 1px solid #cbd4cc;
    border-radius: 10px;
    background: #fcfdfc;
    color: #17221e;
    selection-background-color: #2d7d6d;
}

QLineEdit {
    min-height: 45px;
    padding: 0 12px;
}

QComboBox {
    min-height: 45px;
    padding: 0 12px;
}

QComboBox:disabled, QLineEdit:disabled, QTextEdit:disabled, QSpinBox#optionInteger:disabled {
    color: #929b95;
    background: #f2f4f2;
    border-color: #dbe0dc;
}

QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
    border: 1px solid #609d8c;
    background: white;
}

QLineEdit:hover, QComboBox:hover, QTextEdit:hover {
    border-color: #aebbb2;
}

QLabel#metadataLabel {
    color: #263c32;
    font-size: 13px;
    font-weight: 600;
}

QComboBox#metadataCombo {
    combobox-popup: 0;
}

QComboBox#metadataCombo::drop-down {
    width: 36px;
    border: none;
    background: transparent;
}

QComboBox#metadataCombo::down-arrow {
    image: none;
}

QComboBox#metadataCombo:enabled:hover {
    background: #f7fbf9;
    border-color: #85ad9e;
}

QComboBox#metadataCombo:enabled:focus, QComboBox#metadataCombo:on {
    background: white;
    border: 2px solid #32816e;
    min-height: 43px;
}

QComboBox#metadataCombo:disabled {
    border-color: #e0e6e1;
    background: #f4f6f4;
}

QComboBox#metadataCombo QAbstractItemView {
    padding: 4px;
    border: 1px solid #b9cec3;
    border-radius: 7px;
    background: white;
    selection-background-color: #e9f3ef;
    selection-color: #174e44;
    outline: none;
}

QTextEdit {
    padding: 10px 12px;
}

QPushButton {
    min-height: 40px;
    padding: 0 18px;
    border: 1px solid #cbd4cc;
    border-radius: 10px;
    background: white;
    color: #17221e;
    font-size: 11px;
    font-weight: 600;
}

QPushButton:hover {
    border-color: #abb8af;
    background: #f8faf8;
}

QPushButton:pressed {
    background: #eef2ee;
}

QPushButton:disabled {
    color: #9aa39d;
    background: #f2f4f2;
    border-color: #dfe4e0;
}

QPushButton#primaryButton {
    min-height: 44px;
    padding: 0 22px;
    border-color: #216b5d;
    background: #216b5d;
    color: white;
}

QPushButton#primaryButton:hover {
    border-color: #174e44;
    background: #174e44;
}

QPushButton#primaryButton:disabled {
    color: #f2f5f3;
    background: #93aaa2;
    border-color: #93aaa2;
}

QPushButton#quietButton {
    min-height: 34px;
    padding: 0 11px;
    border-color: transparent;
    background: transparent;
    color: #68736d;
}

QPushButton#quietButton:hover {
    border-color: #dde3dd;
    background: #f6f8f5;
}

QPushButton#smallButton {
    min-height: 30px;
    padding: 0 11px;
    border-radius: 8px;
    font-size: 9px;
}

QPushButton#darkButton {
    min-height: 30px;
    padding: 0 11px;
    border-color: #20322b;
    border-radius: 8px;
    background: #20322b;
    color: white;
    font-size: 9px;
}

QPushButton#darkButton:hover {
    background: #0e1e18;
}

QMessageBox#uploadCheckDialog {
    background: #ffffff;
}

QMessageBox#uploadCheckDialog QLabel {
    background: transparent;
    color: #17221e;
    font-size: 14px;
    selection-background-color: #216b5d;
    selection-color: white;
}

QMessageBox#uploadCheckDialog QPushButton#primaryButton {
    min-height: 34px;
    min-width: 48px;
    border-radius: 8px;
    font-size: 13px;
}

QFrame#noticeError, QFrame#noticeSuccess {
    border-radius: 10px;
}

QFrame#noticeError {
    border: 1px solid #efd2cd;
    background: #fff2ef;
}

QFrame#noticeSuccess {
    border: 1px solid #c9e2d7;
    background: #f0f8f4;
}

QLabel#errorText {
    color: #7c3029;
    font-size: 11px;
}

QLabel#successTitle {
    color: #175b45;
    font-size: 11px;
    font-weight: 700;
}

QLabel#successPath {
    color: #4f7466;
    font-family: "Cascadia Code", "Consolas";
    font-size: 9px;
}

QFrame#callout {
    border: 1px dashed #d6ded8;
    border-radius: 12px;
    background: #f9fbf9;
}

QFrame#callout[active="true"] {
    border: 1px solid #bcd8cd;
    background: #f3f9f6;
}

QLabel#calloutIcon {
    min-width: 32px;
    max-width: 32px;
    min-height: 32px;
    max-height: 32px;
    border-radius: 9px;
    background: #e7f1ed;
    color: #216b5d;
    font-size: 15px;
    qproperty-alignment: AlignCenter;
}

QLabel#calloutCaption {
    color: #68736d;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.8px;
}

QLabel#calloutValue {
    color: #26342d;
    font-size: 14px;
    font-weight: 600;
}

QLabel#sourceBadge {
    padding: 4px 8px;
    border: 1px solid #d4e3dc;
    border-radius: 9px;
    background: white;
    color: #587267;
    font-size: 11px;
}

QFrame#separator {
    min-height: 1px;
    max-height: 1px;
    background: #edf0ed;
}

QLabel#completionHint {
    color: #68736d;
    font-size: 12px;
}

QFrame#selectionSummary {
    border: 1px solid #dde3dd;
    border-radius: 11px;
    background: #fafbfa;
}

QFrame#summaryCell {
    border-right: 1px solid #dde3dd;
    background: transparent;
}

QFrame#summaryCell[step="true"] {
    border-right: none;
    background: #e9f3ef;
}

QLabel#summaryCaption {
    color: #8a948e;
    font-size: 8px;
    font-weight: 700;
}

QLabel#summaryValue {
    color: #26342d;
    font-size: 10px;
    font-weight: 600;
}

QFrame#selectionSummary QLabel#summaryValue[step="true"] {
    color: #174e44;
}

QLabel#characterCount {
    color: #9aa39d;
    font-size: 8px;
}

QFrame#fileCard {
    border: 1px solid #dde3dd;
    border-radius: 14px;
    background: white;
}

QLabel#fileCardTitle {
    color: #2a3731;
    font-size: 11px;
    font-weight: 700;
}

QLabel#fileCardDescription {
    color: #68736d;
    font-size: 9px;
}

QLabel#fileCount {
    min-width: 20px;
    max-height: 20px;
    padding: 0 6px;
    border-radius: 10px;
    background: #e9f3ef;
    color: #216b5d;
    font-size: 8px;
    font-weight: 700;
    qproperty-alignment: AlignCenter;
}

QFrame#pickerZone {
    border: 1px dashed #ccd6ce;
    border-radius: 10px;
    background: #f9faf9;
}

QLabel#pickerIcon {
    min-width: 31px;
    max-width: 31px;
    min-height: 31px;
    max-height: 31px;
    border-radius: 8px;
    background: #eef3ef;
    color: #577369;
    font-size: 14px;
    qproperty-alignment: AlignCenter;
}

QLabel#pickerTitle {
    color: #27352e;
    font-size: 10px;
    font-weight: 600;
}

QLabel#pickerHint {
    color: #87918b;
    font-size: 8px;
}

QFrame#fileRow {
    min-height: 34px;
    border-bottom: 1px solid #eff2ef;
    background: transparent;
}

QLabel#fileName {
    color: #3d4943;
    font-size: 10px;
    font-weight: 600;
}

QLabel#filePath {
    color: #98a19b;
    font-size: 8px;
}

QPushButton#removeButton {
    min-width: 22px;
    max-width: 22px;
    min-height: 22px;
    max-height: 22px;
    padding: 0;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: #8c9790;
    font-size: 15px;
}

QPushButton#removeButton:hover {
    background: #fff2ef;
    color: #a33d33;
}

QLabel#sectionTitle {
    color: #26342d;
    font-size: 11px;
    font-weight: 700;
}

QLabel#sectionSubtitle {
    color: #8e9892;
    font-size: 8px;
}

QLabel#publishPathHint {
    background: #fff5c7;
    color: #704d08;
    border: 1px solid #f1d77a;
    border-radius: 7px;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 600;
}

QFrame#optionsHost {
    background: transparent;
    border: none;
}

QLabel#optionLabel {
    color: #34483f;
    font-size: 12px;
    font-weight: 600;
}

QLabel#optionHint {
    color: #75827b;
    font-size: 11px;
}

QLineEdit#optionPath, QSpinBox#optionInteger {
    min-height: 32px;
    padding: 0 10px;
    border-radius: 7px;
    font-size: 12px;
}

QCheckBox#optionBool {
    spacing: 7px;
    padding: 0 6px;
    color: #34483f;
    font-size: 12px;
    font-weight: 600;
}

QCheckBox#optionBool:checked {
    color: #216b5d;
}

QCheckBox#optionBool:disabled {
    color: #929b95;
}

QSpinBox#optionInteger {
    min-width: 92px;
}

QLineEdit#optionPath:focus, QSpinBox#optionInteger:focus {
    border-color: #2d7d6d;
}

QPushButton#optionAdd, QPushButton#optionFile {
    min-height: 26px;
    padding: 0 10px;
    border-radius: 7px;
    color: #216b5d;
    border-color: #bed9cf;
}

QPushButton#optionAdd {
    border-style: dashed;
}

QPushButton#optionAdd:hover, QPushButton#optionFile {
    background: #e8f4ee;
    border-color: #cce5da;
}

QPushButton#optionFile:hover {
    color: #a14035;
    background: #fff1ef;
    border-color: #efc7c1;
}

QScrollArea#optionFiles QScrollBar:horizontal {
    height: 6px;
    background: transparent;
}

QScrollArea#optionFiles QScrollBar::handle:horizontal {
    background: #cbd7d0;
    min-width: 24px;
    border-radius: 3px;
}

QScrollArea#optionFiles QScrollBar::add-line:horizontal,
QScrollArea#optionFiles QScrollBar::sub-line:horizontal {
    width: 0;
}

QFrame#optionPanel, QFrame#optionsPlaceholder {
    border: 1px solid #e4e8e4;
    border-radius: 12px;
    background: #fafbfa;
}

QFrame#optionPanel:disabled, QFrame#optionsPlaceholder:disabled {
    border-color: #e6eae6;
    background: #f4f6f3;
}

QFrame#optionPanel QLabel:disabled, QFrame#optionPanel QPushButton:disabled,
QFrame#optionsPlaceholder:disabled QLabel {
    color: #9aa39d;
}

QLabel#optionsIcon {
    min-width: 35px;
    max-width: 35px;
    min-height: 35px;
    max-height: 35px;
    border: 1px solid #e0e6e1;
    border-radius: 9px;
    background: white;
    color: #839087;
    font-size: 15px;
    qproperty-alignment: AlignCenter;
}

QLabel#optionsTitle {
    color: #56615b;
    font-size: 11px;
    font-weight: 600;
}

QLabel#optionsText {
    color: #8d9791;
    font-size: 10px;
}

QLabel#targetCaption {
    color: #8b9690;
    font-size: 8px;
    font-weight: 600;
}

QLabel#targetPath {
    color: #4c5f56;
    font-family: "Cascadia Code", "Consolas";
    font-size: 9px;
}

QLabel#mutedNote {
    color: #7c8780;
    font-size: 9px;
}

QScrollBar:vertical {
    width: 10px;
    margin: 3px;
    border: none;
    background: transparent;
}

QScrollBar::handle:vertical {
    min-height: 34px;
    border-radius: 4px;
    background: #cbd4cc;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QToolTip {
    padding: 6px;
    border: 1px solid #cbd4cc;
    border-radius: 6px;
    background: white;
    color: #334039;
}
"""
