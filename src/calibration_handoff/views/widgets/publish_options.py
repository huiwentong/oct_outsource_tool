from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

StepOptionsFactory = Callable[
    [str, dict[str, Any], Callable[[dict[str, Any]], None]],
    QWidget,
]

# Register one factory per detected step. The host swaps the component without
# changing the publish page itself.
PUBLISH_OPTION_COMPONENTS: dict[str, StepOptionsFactory] = {}


class PublishOptionsHost(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setStyleSheet("background: transparent; border: none;")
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

        factory = PUBLISH_OPTION_COMPONENTS.get(step)
        if factory and self._on_change:
            widget = factory(step, self._value, self._on_change)
        else:
            widget = self._placeholder(step)
        self._layout.addWidget(widget)

    def set_value(self, value: dict[str, Any]) -> None:
        self._value = value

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
        title = QLabel("Publish options")
        title.setObjectName("optionsTitle")
        text = QLabel(
            f"当前 Step：{step or 'unknown'}。\n"
            "后续可按 Step 注册并载入对应的配置表单。"
        )
        text.setObjectName("optionsText")
        text.setWordWrap(True)
        copy.addWidget(title)
        copy.addWidget(text)
        layout.addWidget(icon)
        layout.addLayout(copy, 1)
        return placeholder
