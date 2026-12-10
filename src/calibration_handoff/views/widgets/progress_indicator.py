from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

from calibration_handoff.models.domain import PageKey
from calibration_handoff.views.theme import repolish


class ProgressIndicator(QWidget):
    STEPS = (
        (PageKey.CONNECTION, "FTP 连接"),
        (PageKey.METADATA, "任务信息"),
        (PageKey.PUBLISH, "上传发布"),
    )

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("progressArea")
        self._circles: list[QLabel] = []
        self._labels: list[QLabel] = []
        self._lines: list[QFrame] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        for index, (_, text) in enumerate(self.STEPS):
            group = QWidget()
            group_layout = QHBoxLayout(group)
            group_layout.setContentsMargins(0, 0, 0, 0)
            group_layout.setSpacing(8)

            circle = QLabel(str(index + 1))
            circle.setObjectName("stepCircle")
            label = QLabel(text)
            label.setObjectName("stepLabel")
            self._circles.append(circle)
            self._labels.append(label)
            group_layout.addWidget(circle)
            group_layout.addWidget(label)
            layout.addWidget(group)

            if index < len(self.STEPS) - 1:
                line = QFrame()
                line.setObjectName("stepLine")
                line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                self._lines.append(line)
                layout.addWidget(line, 1)

        self.set_active(PageKey.CONNECTION)

    def set_active(self, active_page: PageKey) -> None:
        active_index = next(
            index for index, (page, _) in enumerate(self.STEPS) if page is active_page
        )
        for index, (circle, label) in enumerate(zip(self._circles, self._labels)):
            if index < active_index:
                state = "complete"
                circle.setText("✓")
            elif index == active_index:
                state = "active"
                circle.setText(str(index + 1))
            else:
                state = "upcoming"
                circle.setText(str(index + 1))
            for widget in (circle, label):
                widget.setProperty("state", state)
                repolish(widget)

        for index, line in enumerate(self._lines):
            line.setProperty("state", "complete" if index < active_index else "upcoming")
            repolish(line)
