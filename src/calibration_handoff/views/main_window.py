from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QShowEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff import __version__
from calibration_handoff.controllers.workflow_controller import WorkflowController
from calibration_handoff.models.domain import (
    AsyncStatus,
    PageKey,
    SelectedEntry,
    SelectedEntryKind,
)
from calibration_handoff.models.workflow import WorkflowState
from calibration_handoff.views.pages import (
    ConnectionPage,
    MetadataPage,
    PublishPage,
)
from calibration_handoff.views.theme import repolish
from calibration_handoff.views.widgets.progress_indicator import ProgressIndicator


class MainWindow(QMainWindow):
    def __init__(self, controller: WorkflowController | None = None) -> None:
        super().__init__()
        self.controller = controller or WorkflowController()
        self._state = self.controller.state

        self.setWindowTitle(f"Calibration Handoff v{__version__}")
        self.setMinimumSize(900, 700)
        self.resize(1120, 840)

        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_topbar())

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(24, 20, 24, 28)
        body_layout.setSpacing(0)

        progress_row = QHBoxLayout()
        self.progress = ProgressIndicator()
        self.progress.setMaximumWidth(680)
        progress_row.addStretch(1)
        progress_row.addWidget(self.progress, 1)
        progress_row.addStretch(1)
        body_layout.addLayout(progress_row)
        body_layout.addSpacing(18)

        self.page_card = QFrame()
        self.page_card.setObjectName("pageCard")
        card_layout = QVBoxLayout(self.page_card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        self.stack = QStackedWidget()
        card_layout.addWidget(self.stack)
        body_layout.addWidget(self.page_card, 1)

        self.connection_page = ConnectionPage()
        self.metadata_page = MetadataPage()
        self.publish_page = PublishPage()
        for page in (self.connection_page, self.metadata_page, self.publish_page):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(page)
            self.stack.addWidget(scroll)

        root_layout.addWidget(body, 1)
        self._connect_actions()
        self.controller.state_changed.connect(self.render_state)
        self.render_state(self.controller.state)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self.testAttribute(Qt.WidgetAttribute.WA_Moved):
            area = self.screen().availableGeometry()
            frame = self.frameGeometry()
            frame.moveCenter(area.center())
            self.move(max(area.left(), frame.left()), max(area.top(), frame.top()))

    def _build_topbar(self) -> QWidget:
        topbar = QWidget()
        topbar.setObjectName("topBar")
        topbar.setFixedHeight(74)
        layout = QHBoxLayout(topbar)
        layout.setContentsMargins(30, 0, 30, 0)
        layout.setSpacing(11)

        mark = QLabel("C")
        mark.setObjectName("brandMark")
        brand = QVBoxLayout()
        brand.setSpacing(0)
        title = QLabel("Calibration Handoff")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Outsource delivery tool")
        subtitle.setObjectName("brandSubtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        layout.addWidget(mark)
        layout.addLayout(brand)
        layout.addStretch(1)
        self.status_label = QLabel("●  等待连接")
        self.status_label.setObjectName("sessionStatus")
        self.status_label.setProperty("status", "idle")
        layout.addWidget(self.status_label)
        return topbar

    def _connect_actions(self) -> None:
        self.connection_page.field_changed.connect(
            self.controller.set_connection_field
        )
        self.connection_page.connect_requested.connect(
            self.controller.connect_ftp
        )

        self.metadata_page.project_changed.connect(
            self.controller.set_project
        )
        self.metadata_page.entity_changed.connect(
            self.controller.set_entity
        )
        self.metadata_page.task_changed.connect(self.controller.set_task)
        self.metadata_page.submit_type_changed.connect(
            self.controller.set_submit_type
        )
        self.metadata_page.back_requested.connect(
            self.controller.reset_session
        )
        self.metadata_page.continue_requested.connect(
            self.controller.go_to_publish
        )

        self.publish_page.comment_changed.connect(self.controller.set_comment)
        self.publish_page.assets_requested.connect(self._pick_assets)
        self.publish_page.asset_folder_requested.connect(self._pick_asset_folder)
        self.publish_page.previews_requested.connect(self._pick_previews)
        self.publish_page.remove_upload_requested.connect(
            self.controller.remove_upload_file
        )
        self.publish_page.remove_preview_requested.connect(
            self.controller.remove_preview
        )
        self.publish_page.publish_options_changed.connect(
            self.controller.set_publish_options
        )
        self.publish_page.back_requested.connect(self.controller.go_to_metadata)
        self.publish_page.submit_requested.connect(self.controller.submit)
        self.controller.upload_check_failed.connect(self._show_upload_check_error)

    def _show_upload_check_error(self, reason: str) -> None:
        dialog = QMessageBox(self)
        dialog.setOption(QMessageBox.Option.DontUseNativeDialog)
        dialog.setObjectName("uploadCheckDialog")
        dialog.setWindowTitle("上传前检查未通过")
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        dialog.setText(reason)
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        confirm = dialog.button(QMessageBox.StandardButton.Ok)
        confirm.setText("确定")
        confirm.setObjectName("primaryButton")
        repolish(confirm)
        dialog.exec()
        dialog.deleteLater()

    def _pick_assets(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择上传文件",
            "",
            "所有文件 (*.*)",
        )
        entries = tuple(
            SelectedEntry(
                path=str(Path(file_path).resolve()),
                name=Path(file_path).name,
                kind=SelectedEntryKind.FILE,
            )
            for file_path in paths
        )
        if entries:
            self.controller.add_upload_files(entries)

    def _pick_asset_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "选择上传文件夹",
            "",
            QFileDialog.Option.ShowDirsOnly,
        )
        if folder:
            path = Path(folder).resolve()
            self.controller.add_upload_files(
                (
                    SelectedEntry(
                        path=str(path),
                        name=path.name,
                        kind=SelectedEntryKind.DIRECTORY,
                    ),
                )
            )

    def _pick_previews(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择 Preview 文件",
            "",
            "Preview videos (*.mov *.mp4)",
        )
        entries = tuple(
            SelectedEntry(
                path=str(Path(file_path).resolve()),
                name=Path(file_path).name,
                kind=SelectedEntryKind.FILE,
            )
            for file_path in paths
        )
        if entries:
            self.controller.add_previews(entries)

    def render_state(self, state: WorkflowState) -> None:
        self._state = state
        page_indices = {
            PageKey.CONNECTION: 0,
            PageKey.METADATA: 1,
            PageKey.PUBLISH: 2,
        }
        self.progress.set_active(state.active_page)
        self.stack.setCurrentIndex(page_indices[state.active_page])
        self.connection_page.render(state)
        self.metadata_page.render(state)
        self.publish_page.render(state)

        connected = state.connection_status is AsyncStatus.SUCCESS
        status = (
            "error"
            if state.connection_status is AsyncStatus.ERROR
            else "success"
            if connected
            else "idle"
        )
        self.status_label.setProperty("status", status)
        self.status_label.setText(
            "●  服务已连接" if connected else "●  等待连接"
        )
        repolish(self.status_label)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.controller.shutdown()
        super().closeEvent(event)
