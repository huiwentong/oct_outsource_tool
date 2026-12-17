from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff.models.domain import AsyncStatus, SubmitType
from calibration_handoff.models.workflow import WorkflowState
from calibration_handoff.views.widgets.file_selection_card import FileSelectionCard
from calibration_handoff.views.widgets.publish_options import PublishOptionsHost


class PublishPage(QWidget):
    comment_changed = Signal(str)
    assets_requested = Signal()
    asset_folder_requested = Signal()
    previews_requested = Signal()
    remove_upload_requested = Signal(str)
    remove_preview_requested = Signal(str)
    publish_options_changed = Signal(object)
    back_requested = Signal()
    submit_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageContent")
        self._state = WorkflowState()
        self._rendering = False

        root = QVBoxLayout(self)
        root.setContentsMargins(34, 27, 34, 27)
        root.setSpacing(0)

        heading_row = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(0)
        eyebrow = QLabel("STEP 03")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("填写发布信息")
        title.setObjectName("pageTitle")
        description = QLabel("素材与预览将上传到当前账号对应的任务目录。")
        description.setObjectName("pageDescription")
        heading.addWidget(eyebrow)
        heading.addSpacing(5)
        heading.addWidget(title)
        heading.addSpacing(5)
        heading.addWidget(description)
        self.back_button = QPushButton("返回任务")
        self.back_button.setObjectName("quietButton")
        self.back_button.clicked.connect(self.back_requested.emit)
        heading_row.addLayout(heading, 1)
        heading_row.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(heading_row)
        root.addSpacing(18)

        self.summary = QFrame()
        self.summary.setObjectName("selectionSummary")
        summary_layout = QHBoxLayout(self.summary)
        summary_layout.setContentsMargins(0, 0, 0, 0)
        summary_layout.setSpacing(0)
        self.summary_values: dict[str, QLabel] = {}
        for key, caption in (
            ("project", "PROJECT"),
            ("entity", "ENTITY"),
            ("task", "TASK"),
            ("submit", "SUBMIT"),
            ("step", "STEP"),
        ):
            cell = QFrame()
            cell.setObjectName("summaryCell")
            if key == "step":
                cell.setProperty("step", "true")
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(11, 8, 11, 8)
            cell_layout.setSpacing(1)
            caption_label = QLabel(caption)
            caption_label.setObjectName("summaryCaption")
            value_label = QLabel("—")
            value_label.setObjectName("summaryValue")
            if key == "step":
                value_label.setProperty("step", "true")
            self.summary_values[key] = value_label
            cell_layout.addWidget(caption_label)
            cell_layout.addWidget(value_label)
            summary_layout.addWidget(cell, 1)
        root.addWidget(self.summary)
        root.addSpacing(15)

        comment_row = QHBoxLayout()
        comment_label = QLabel("Comment *")
        comment_label.setObjectName("fieldLabel")
        self.character_count = QLabel("0 / 2000")
        self.character_count.setObjectName("characterCount")
        comment_row.addWidget(comment_label)
        comment_row.addStretch(1)
        comment_row.addWidget(self.character_count)
        root.addLayout(comment_row)
        root.addSpacing(5)
        self.comment_edit = QTextEdit()
        self.comment_edit.setPlaceholderText(
            "说明本次提交、需要关注的问题或校准内容…"
        )
        self.comment_edit.setMinimumHeight(92)
        self.comment_edit.setMaximumHeight(120)
        self.comment_edit.textChanged.connect(self._comment_edited)
        root.addWidget(self.comment_edit)
        root.addSpacing(15)

        files_row = QHBoxLayout()
        files_row.setSpacing(14)
        self.upload_card = FileSelectionCard(
            "Upload files",
            "本次提交需要的全部素材",
        )
        self.previews_card = FileSelectionCard(
            "Previews",
            "用于快速审核的视频预览",
            preview=True,
        )
        self.upload_card.pick_files_requested.connect(self.assets_requested.emit)
        self.upload_card.pick_folder_requested.connect(
            self.asset_folder_requested.emit
        )
        self.upload_card.remove_requested.connect(
            self.remove_upload_requested.emit
        )
        self.previews_card.pick_files_requested.connect(
            self.previews_requested.emit
        )
        self.previews_card.remove_requested.connect(
            self.remove_preview_requested.emit
        )
        files_row.addWidget(self.upload_card, 1)
        files_row.addWidget(self.previews_card, 1)
        root.addLayout(files_row)
        root.addSpacing(15)

        options_header = QHBoxLayout()
        options_title = QLabel("Publish options")
        options_title.setObjectName("sectionTitle")
        self.options_hint = QLabel("动态配置区")
        self.options_hint.setObjectName("sectionSubtitle")
        options_header.addWidget(options_title)
        options_header.addStretch(1)
        options_header.addWidget(self.options_hint)
        root.addLayout(options_header)
        root.addSpacing(6)
        path_hint = QLabel(
            "发布选项中的文件必须已加入 upload_files。可填写本地绝对路径或上传相对路径（如 Textures/color.exr）。"
        )
        path_hint.setObjectName("publishPathHint")
        path_hint.setWordWrap(True)
        root.addWidget(path_hint)
        root.addSpacing(6)
        self.options_host = PublishOptionsHost()
        self.options_host.bind("", {}, self.publish_options_changed.emit)
        root.addWidget(self.options_host)

        root.addSpacing(13)
        self.error_notice = QFrame()
        self.error_notice.setObjectName("noticeError")
        error_layout = QHBoxLayout(self.error_notice)
        error_layout.setContentsMargins(11, 8, 11, 8)
        error_dot = QLabel("●")
        error_dot.setStyleSheet("color: #c15a4e; font-size: 8px;")
        self.error_label = QLabel()
        self.error_label.setObjectName("errorText")
        self.error_label.setTextFormat(Qt.TextFormat.PlainText)
        self.error_label.setWordWrap(True)
        error_layout.addWidget(error_dot)
        error_layout.addWidget(self.error_label, 1)
        self.error_notice.hide()
        root.addWidget(self.error_notice)

        self.success_notice = QFrame()
        self.success_notice.setObjectName("noticeSuccess")
        success_layout = QHBoxLayout(self.success_notice)
        success_layout.setContentsMargins(11, 9, 11, 9)
        success_icon = QLabel("✓")
        success_icon.setStyleSheet(
            "min-width: 22px; max-width: 22px; min-height: 22px; max-height: 22px;"
            "border-radius: 11px; background: #dff1e8; color: #175b45;"
            "font-weight: 700; qproperty-alignment: AlignCenter;"
        )
        success_text = QVBoxLayout()
        success_text.setSpacing(0)
        self.success_title = QLabel()
        self.success_title.setObjectName("successTitle")
        self.success_path = QLabel()
        self.success_path.setObjectName("successPath")
        success_text.addWidget(self.success_title)
        success_text.addWidget(self.success_path)
        success_layout.addWidget(success_icon)
        success_layout.addLayout(success_text, 1)
        self.success_notice.hide()
        root.addWidget(self.success_notice)

        root.addSpacing(14)
        separator = QFrame()
        separator.setObjectName("separator")
        root.addWidget(separator)
        root.addSpacing(13)

        action_row = QHBoxLayout()
        target = QVBoxLayout()
        target.setSpacing(1)
        target_caption = QLabel("上传位置")
        target_caption.setObjectName("targetCaption")
        self.target_path = QLabel("—")
        self.target_path.setObjectName("targetPath")
        target.addWidget(target_caption)
        target.addWidget(self.target_path)
        self.submit_button = QPushButton("提交并上传  ↑")
        self.submit_button.setObjectName("primaryButton")
        self.submit_button.setMinimumWidth(146)
        self.submit_button.clicked.connect(self._submit)
        action_row.addLayout(target, 1)
        action_row.addWidget(self.submit_button)
        root.addLayout(action_row)
        root.addStretch(1)

    def _submit(self) -> None:
        if self.options_host.validate_inputs():
            self.submit_requested.emit()

    def _comment_edited(self) -> None:
        text = self.comment_edit.toPlainText()
        self.character_count.setText(f"{len(text)} / 2000")
        if not self._rendering:
            self.comment_changed.emit(text)

    def render(self, state: WorkflowState) -> None:
        self._state = state
        if (
            state.project is None
            or state.entity is None
            or state.task is None
            or state.submit_type is None
        ):
            return

        self._rendering = True
        if self.comment_edit.toPlainText() != state.comment:
            blocker = QSignalBlocker(self.comment_edit)
            self.comment_edit.setPlainText(state.comment)
            del blocker
        self.character_count.setText(f"{len(state.comment)} / 2000")
        self._rendering = False

        self.summary_values["project"].setText(state.project.name)
        self.summary_values["entity"].setText(state.entity.name)
        self.summary_values["task"].setText(state.task.name)
        self.summary_values["submit"].setText(state.submit_type.value.capitalize())
        self.summary_values["step"].setText(state.task.step)
        self.target_path.setText(
            f"/{state.connection_form.username}/{state.entity.name}/{state.task.step}"
        )

        self.upload_card.set_entries(state.upload_files)
        self.previews_card.set_entries(state.previews)
        self.options_host.set_value(state.publish_options)
        self.options_host.set_step(state.task.step)
        publish_options_enabled = state.submit_type is SubmitType.PUBLISH
        self.options_hint.setText(
            "动态配置区" if publish_options_enabled else "Daily 不适用"
        )

        loading = state.submission_status is AsyncStatus.LOADING
        succeeded = state.submission_status is AsyncStatus.SUCCESS
        disabled = loading or succeeded
        self.options_host.setEnabled(publish_options_enabled and not disabled)
        self.back_button.setEnabled(not loading)
        self.comment_edit.setEnabled(not disabled)
        self.upload_card.set_disabled(disabled)
        self.previews_card.set_disabled(disabled)
        self.submit_button.setEnabled(not disabled)
        self.submit_button.setText(
            (state.submission_stage or "正在上传…")
            if loading
            else "上传完成"
            if succeeded
            else "提交并上传  ↑"
        )

        has_error = state.submission_status is AsyncStatus.ERROR
        self.error_notice.setVisible(has_error)
        self.error_label.setText(state.submission_error)
        self.success_notice.setVisible(succeeded)
        if succeeded:
            self.success_title.setText(
                f"上传完成，共 {state.uploaded_file_count} 个文件"
            )
            self.success_path.setText(state.result_directory or "")
