from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff.models.domain import AsyncStatus, SubmitType
from calibration_handoff.models.workflow import (
    WorkflowState,
    metadata_complete,
)
from calibration_handoff.views.theme import repolish


class MetadataPage(QWidget):
    project_changed = Signal(object)
    entity_changed = Signal(object)
    task_changed = Signal(object)
    submit_type_changed = Signal(object)
    back_requested = Signal()
    continue_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageContent")
        self._rendering = False
        self._state = WorkflowState()

        root = QVBoxLayout(self)
        root.setContentsMargins(34, 28, 34, 28)
        root.setSpacing(0)

        heading_row = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(0)
        eyebrow = QLabel("STEP 02")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("选择任务信息")
        title.setObjectName("pageTitle")
        description = QLabel("请按顺序选择。上一项确定后，下一项才会启用。")
        description.setObjectName("pageDescription")
        heading.addWidget(eyebrow)
        heading.addSpacing(5)
        heading.addWidget(title)
        heading.addSpacing(5)
        heading.addWidget(description)
        self.back_button = QPushButton("返回 FTP")
        self.back_button.setObjectName("quietButton")
        self.back_button.clicked.connect(self.back_requested.emit)
        heading_row.addLayout(heading, 1)
        heading_row.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(heading_row)
        root.addSpacing(25)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(20)
        self.project_combo, _ = self._add_combo_field(
            grid,
            0,
            0,
            "Project *",
        )
        self.entity_combo, self.entity_hint = self._add_combo_field(
            grid,
            0,
            1,
            "Entity *",
        )
        self.task_combo, self.task_hint = self._add_combo_field(
            grid,
            1,
            0,
            "Task name *",
        )
        self.submit_combo, _ = self._add_combo_field(
            grid,
            1,
            1,
            "Submit type *",
        )
        root.addLayout(grid)

        self.entity_hint.setObjectName("fieldHint")
        self.entity_hint.hide()
        self.task_hint.setObjectName("fieldHint")
        self.task_hint.hide()

        root.addSpacing(15)
        self.error_notice, self.error_label = self._make_notice()
        self.error_notice.hide()
        root.addWidget(self.error_notice)
        root.addSpacing(20)

        self.callout = QFrame()
        self.callout.setObjectName("callout")
        callout_layout = QHBoxLayout(self.callout)
        callout_layout.setContentsMargins(13, 11, 13, 11)
        callout_layout.setSpacing(11)
        icon = QLabel("✦")
        icon.setObjectName("calloutIcon")
        callout_text = QVBoxLayout()
        callout_text.setSpacing(1)
        caption = QLabel("DETECTED STEP")
        caption.setObjectName("calloutCaption")
        self.step_value = QLabel("选择 Task 后自动识别")
        self.step_value.setObjectName("calloutValue")
        callout_text.addWidget(caption)
        callout_text.addWidget(self.step_value)
        self.source_badge = QLabel()
        self.source_badge.setObjectName("sourceBadge")
        self.source_badge.hide()
        callout_layout.addWidget(icon)
        callout_layout.addLayout(callout_text)
        callout_layout.addStretch(1)
        callout_layout.addWidget(self.source_badge)
        root.addWidget(self.callout)

        root.addSpacing(22)
        separator = QFrame()
        separator.setObjectName("separator")
        root.addWidget(separator)
        root.addSpacing(17)

        action_row = QHBoxLayout()
        self.completion_hint = QLabel("请完成全部 4 项必填信息")
        self.completion_hint.setObjectName("completionHint")
        self.continue_button = QPushButton("继续填写  →")
        self.continue_button.setObjectName("primaryButton")
        self.continue_button.setEnabled(False)
        self.continue_button.clicked.connect(self.continue_requested.emit)
        action_row.addWidget(self.completion_hint)
        action_row.addStretch(1)
        action_row.addWidget(self.continue_button)
        root.addLayout(action_row)
        root.addStretch(1)

        self.project_combo.currentIndexChanged.connect(self._project_selected)
        self.entity_combo.currentIndexChanged.connect(self._entity_selected)
        self.task_combo.currentIndexChanged.connect(self._task_selected)
        self.submit_combo.currentIndexChanged.connect(self._submit_type_selected)

    def _add_combo_field(
        self,
        grid: QGridLayout,
        row: int,
        column: int,
        label_text: str,
    ) -> tuple[QComboBox, QLabel]:
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        label = QLabel(label_text)
        label.setObjectName("fieldLabel")
        combo = QComboBox()
        hint = QLabel()
        hint.setObjectName("fieldHint")
        hint.hide()
        layout.addWidget(label)
        layout.addWidget(combo)
        layout.addWidget(hint)
        grid.addWidget(block, row, column)
        return combo, hint

    @staticmethod
    def _make_notice() -> tuple[QFrame, QLabel]:
        notice = QFrame()
        notice.setObjectName("noticeError")
        layout = QHBoxLayout(notice)
        layout.setContentsMargins(11, 9, 11, 9)
        dot = QLabel("●")
        dot.setStyleSheet("color: #c15a4e; font-size: 8px;")
        text = QLabel()
        text.setObjectName("errorText")
        text.setWordWrap(True)
        layout.addWidget(dot)
        layout.addWidget(text, 1)
        return notice, text

    @staticmethod
    def _set_options(
        combo: QComboBox,
        placeholder: str,
        options: tuple,
        selected_path: str | None,
    ) -> None:
        blocker = QSignalBlocker(combo)
        combo.clear()
        combo.addItem(placeholder, None)
        for option in options:
            combo.addItem(option.name, option.path)
        index = combo.findData(selected_path) if selected_path else 0
        combo.setCurrentIndex(max(index, 0))
        del blocker

    def _selected_option(self, combo: QComboBox, options: tuple):
        path = combo.currentData()
        if path is None:
            return None
        return next((option for option in options if option.path == path), None)

    def _project_selected(self, _index: int) -> None:
        if not self._rendering:
            self.project_changed.emit(
                self._selected_option(self.project_combo, self._state.projects)
            )

    def _entity_selected(self, _index: int) -> None:
        if not self._rendering:
            self.entity_changed.emit(
                self._selected_option(self.entity_combo, self._state.entities)
            )

    def _task_selected(self, _index: int) -> None:
        if not self._rendering:
            self.task_changed.emit(
                self._selected_option(self.task_combo, self._state.tasks)
            )

    def _submit_type_selected(self, _index: int) -> None:
        if self._rendering:
            return
        value = self.submit_combo.currentData()
        self.submit_type_changed.emit(SubmitType(value) if value else None)

    def render(self, state: WorkflowState) -> None:
        self._state = state
        self._rendering = True

        entity_placeholder = (
            "正在读取…"
            if state.entities_status is AsyncStatus.LOADING
            else "选择 Entity"
        )
        task_placeholder = (
            "正在读取…"
            if state.tasks_status is AsyncStatus.LOADING
            else "选择 Task name"
        )
        self._set_options(
            self.project_combo,
            "选择 Project",
            state.projects,
            state.project.path if state.project else None,
        )
        self._set_options(
            self.entity_combo,
            entity_placeholder,
            state.entities,
            state.entity.path if state.entity else None,
        )
        self._set_options(
            self.task_combo,
            task_placeholder,
            state.tasks,
            state.task.path if state.task else None,
        )

        submit_blocker = QSignalBlocker(self.submit_combo)
        self.submit_combo.clear()
        self.submit_combo.addItem("选择 Submit type", None)
        self.submit_combo.addItem("Daily", SubmitType.DAILY.value)
        self.submit_combo.addItem("Publish", SubmitType.PUBLISH.value)
        submit_index = (
            self.submit_combo.findData(state.submit_type.value)
            if state.submit_type
            else 0
        )
        self.submit_combo.setCurrentIndex(max(submit_index, 0))
        del submit_blocker

        self.project_combo.setEnabled(
            state.connection_status is AsyncStatus.SUCCESS
        )
        self.entity_combo.setEnabled(
            state.project is not None
            and state.entities_status is not AsyncStatus.LOADING
        )
        self.task_combo.setEnabled(
            state.entity is not None
            and state.tasks_status is not AsyncStatus.LOADING
        )
        self.submit_combo.setEnabled(state.task is not None)
        self._rendering = False

        self.entity_hint.setVisible(
            state.project is not None
            and state.entities_status is AsyncStatus.SUCCESS
            and not state.entities
        )
        self.entity_hint.setText("该项目下没有 Entity 文件夹")
        self.entity_hint.setProperty("tone", "warning")
        repolish(self.entity_hint)

        self.task_hint.setVisible(
            state.entity is not None
            and state.tasks_status is AsyncStatus.SUCCESS
            and not state.tasks
        )
        self.task_hint.setText("该 Entity 下没有 Task 文件夹")
        self.task_hint.setProperty("tone", "warning")
        repolish(self.task_hint)

        error = (
            state.entities_error
            or state.tasks_error
            or state.step_error
            or state.connection_error
        )
        self.error_notice.setVisible(bool(error))
        self.error_label.setText(error)

        active = state.task is not None
        self.callout.setProperty("active", "true" if active else "false")
        repolish(self.callout)
        if state.task is None:
            step_text = "选择 Task 后自动识别"
        elif state.step_status is AsyncStatus.LOADING:
            step_text = "正在通过 API 识别…"
        elif state.step_status is AsyncStatus.ERROR:
            step_text = "Step 识别失败"
        else:
            step_text = state.task.step or "等待识别"
        self.step_value.setText(step_text)
        self.source_badge.setVisible(active)
        if state.task:
            if state.step_status is AsyncStatus.LOADING:
                self.source_badge.setText("API 识别中")
            elif state.step_status is AsyncStatus.ERROR:
                self.source_badge.setText("识别失败")
            else:
                self.source_badge.setText("来自 API")

        complete = metadata_complete(state)
        if complete:
            completion_text = "任务信息已完整"
        elif state.task and state.step_status is AsyncStatus.LOADING:
            completion_text = "正在识别 Step"
        else:
            completion_text = "请完成全部 4 项必填信息"
        self.completion_hint.setText(completion_text)
        self.continue_button.setEnabled(complete)
