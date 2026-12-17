from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, fields
from typing import Any, get_origin

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff.models.domain import PUBLISH_OPTION_COMPONENTS

FIELD_LABELS = {
    "is_split_task": "拆分任务",
    "ma_file": "Maya 文件",
    "zb_file": "ZBrush 文件",
    "extra_files": "附加文件",
    "src_tex_files": "源贴图",
    "turntable_frame_step": "转台帧步长",
    "submit_picker_files": "Picker 文件",
}


class OptionListWidget(QWidget):
    changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.data = []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.addbutton = QPushButton("＋ 添加")
        self.addbutton.setObjectName("optionAdd")
        self.addbutton.setCursor(Qt.CursorShape.PointingHandCursor)
        self.addbutton.clicked.connect(self.add_list_item)
        row.addWidget(self.addbutton)

        self.hint = QLabel("可添加多个文件路径")
        self.hint.setObjectName("optionHint")
        row.addWidget(self.hint)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("optionFiles")
        self.scroll.setWidgetResizable(True)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFixedHeight(38)
        items = QWidget()
        self.list_lay = QHBoxLayout(items)
        self.list_lay.setContentsMargins(0, 0, 0, 0)
        self.list_lay.setSpacing(6)
        self.list_lay.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.scroll.setWidget(items)
        row.addWidget(self.scroll, 1)

    def add_list_item(self):
        text, ok = QInputDialog.getText(self, "添加文件", "文件路径")
        if not ok or not text.strip():
            return
        button = QPushButton()
        button.setObjectName("optionFile")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(f"{text}\n点击移除")
        button.setAccessibleName(f"移除 {text}")
        label = button.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, 180)
        button.setText(label.replace("&", "&&") + "   ×")
        button.clicked.connect(lambda: self.delete_button(button))
        self.hint.hide()
        self.list_lay.addWidget(button)
        self.data.append(text)
        self.changed.emit(self.data)

    def delete_button(self, button):
        self.data.pop(self.list_lay.indexOf(button))
        self.list_lay.removeWidget(button)
        button.hide()
        button.deleteLater()
        self.hint.setVisible(not self.data)
        self.changed.emit(self.data)


class OptionDictWidget(QWidget):
    changed = Signal(object)

    def __init__(self, value: dict) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.editor = QTextEdit()
        self.editor.setAcceptRichText(False)
        self.editor.setTabChangesFocus(True)
        self.editor.setFixedHeight(116)
        self.editor.setPlaceholderText('输入 JSON 对象，例如 {"quality": "high"}')
        self.editor.setPlainText(json.dumps(value, ensure_ascii=False, indent=2))
        self.error = QLabel()
        self.error.setObjectName("errorText")
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.editor)
        layout.addWidget(self.error)
        self.editor.textChanged.connect(self._parse)

    def _parse(self) -> None:
        text = self.editor.toPlainText()
        try:
            value = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError as exc:
            message = f"JSON 格式有误，请检查第 {exc.lineno} 行第 {exc.colno} 列。"
        else:
            message = "" if isinstance(value, dict) else "请输入以 { } 包裹的 JSON 对象。"
        self.error.setText(message)
        self.error.setVisible(bool(message))
        if not message:
            self.changed.emit(value)


class OptionComponent(QFrame):
    def __init__(
        self,
        stepModel,
        on_change: Callable[[dict[str, Any]], None],
    ) -> None:
        super().__init__()
        self.setObjectName("optionPanel")
        self.stepModel = stepModel()
        self._on_change = on_change
        grid = QGridLayout(self)
        grid.setContentsMargins(14, 10, 14, 10)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        inputs = [f for f in fields(self.stepModel) if f.type in ("str", str)]
        int_inputs = [f for f in fields(self.stepModel) if f.type in ("int", int)]
        bool_inputs = [f for f in fields(self.stepModel) if f.type in ("bool", bool)]
        for index, field in enumerate(inputs + int_inputs):
            name = field.name
            label = self._label(name)
            if field.type in ("int", int):
                edit = QSpinBox()
                edit.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
                edit.setObjectName("optionInteger")
                edit.setRange(1 if name == "turntable_frame_step" else -(2**31), 2**31 - 1)
                edit.setValue(getattr(self.stepModel, name))
                edit.valueChanged.connect(lambda value, key=name: self.set_value(key, value))
            else:
                edit = QLineEdit()
                edit.setObjectName("optionPath")
                edit.setPlaceholderText(f"输入{label.text()}路径")
                edit.setClearButtonEnabled(True)
                edit.textChanged.connect(lambda text, key=name: self.set_value(key, text))
            label.setBuddy(edit)
            grid.addWidget(label, 0, index * 2)
            grid.addWidget(edit, 0, index * 2 + 1)
            grid.setColumnStretch(index * 2 + 1, 1 if field.type in ("str", str) else 0)

        for index, field in enumerate(bool_inputs):
            name = field.name
            checkbox = QCheckBox(FIELD_LABELS.get(name, name))
            checkbox.setObjectName("optionBool")
            checkbox.setToolTip(name)
            checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
            checkbox.setChecked(getattr(self.stepModel, name))
            checkbox.toggled.connect(lambda checked, key=name: self.set_value(key, checked))
            grid.addWidget(checkbox, 0, 2 * (len(inputs) + len(int_inputs)) + index)

        for field in fields(self.stepModel):
            kind = get_origin(field.type) or field.type
            if not isinstance(kind, str):
                kind = getattr(kind, "__name__", "")
            if kind.startswith("list"):
                widget = OptionListWidget()
            elif kind.startswith("dict"):
                widget = OptionDictWidget(getattr(self.stepModel, field.name))
            else:
                continue
            row = grid.rowCount()
            widget.changed.connect(lambda value, key=field.name: self.set_value(key, value))
            grid.addWidget(self._label(field.name), row, 0)
            grid.addWidget(widget, row, 1, 1, -1)

        self._on_change(asdict(self.stepModel))

    @staticmethod
    def _label(name: str) -> QLabel:
        label = QLabel(FIELD_LABELS.get(name, name))
        label.setObjectName("optionLabel")
        label.setToolTip(name)
        return label

    def set_value(self, name, value) -> None:
        setattr(self.stepModel, name, value)
        self._on_change(asdict(self.stepModel))


class PublishOptionsHost(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("optionsHost")
        self._step = ""
        self._value: dict[str, Any] = {}
        self._on_change: Callable[[dict[str, Any]], None] | None = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self.set_step("")

    def bind(
        self,
        step: str,
        value: dict[str, Any],
        on_change: Callable[[dict[str, Any]], None],
    ) -> None:
        self._on_change = on_change
        self._value = value
        self.set_step(step, force=True)

    def set_step(self, step: str, *, force: bool = False) -> None:
        if not force and step == self._step:
            return
        self._step = step
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        factory = PUBLISH_OPTION_COMPONENTS.get(step.strip().lower())
        if factory and self._on_change:
            widget = OptionComponent(factory, self._on_change)
        else:
            widget = self._placeholder(step)
        self._layout.addWidget(widget)

    def set_value(self, value: dict[str, Any]) -> None:
        self._value = value

    def validate_inputs(self) -> bool:
        panel = self._layout.itemAt(0).widget() if self._layout.count() else None
        if panel is not None and self.isEnabled():
            for widget in panel.findChildren(OptionDictWidget):
                if widget.error.text():
                    widget.editor.setFocus()
                    return False
        return True

    @staticmethod
    def _placeholder(step: str) -> QWidget:
        placeholder = QFrame()
        placeholder.setObjectName("optionsPlaceholder")
        layout = QHBoxLayout(placeholder)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        icon = QLabel("⚙")
        icon.setObjectName("optionsIcon")
        copy = QVBoxLayout()
        copy.setSpacing(1)
        title = QLabel("暂无发布选项")
        title.setObjectName("optionsTitle")
        text = QLabel(
            f"当前环节（{step}）暂无可配置项。"
            if step
            else "选择任务后，这里将显示对应的发布选项。"
        )
        text.setObjectName("optionsText")
        text.setWordWrap(True)
        copy.addWidget(title)
        copy.addWidget(text)
        layout.addWidget(icon)
        layout.addLayout(copy, 1)
        return placeholder
