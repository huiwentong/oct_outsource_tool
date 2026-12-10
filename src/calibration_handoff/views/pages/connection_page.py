from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff.models.domain import AsyncStatus
from calibration_handoff.models.workflow import WorkflowState


class ConnectionPage(QWidget):
    field_changed = Signal(str, str)
    connect_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageContent")
        self._rendering = False

        outer = QHBoxLayout(self)
        outer.setContentsMargins(34, 32, 34, 32)
        outer.addStretch(1)

        panel = QFrame()
        panel.setMinimumWidth(560)
        panel.setMaximumWidth(620)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)

        eyebrow = QLabel("STEP 01")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("连接 FTP")
        title.setObjectName("pageTitle")
        description = QLabel("使用外包账号连接。凭据仅保留在当前运行会话中。")
        description.setObjectName("pageDescription")

        panel_layout.addWidget(eyebrow)
        panel_layout.addSpacing(5)
        panel_layout.addWidget(title)
        panel_layout.addSpacing(6)
        panel_layout.addWidget(description)
        panel_layout.addSpacing(25)

        address_row = QHBoxLayout()
        address_row.setSpacing(12)
        self.host_input = self._add_field(address_row, "FTP 地址", "ftp.example.com")
        self.port_input = self._add_field(address_row, "端口", "21")
        self.port_input.setMaximumWidth(118)
        panel_layout.addLayout(address_row)
        panel_layout.addSpacing(15)

        self.username_input = self._add_stacked_field(
            panel_layout,
            "用户名",
            "请输入 FTP 用户名",
        )
        panel_layout.addSpacing(15)
        self.password_input = self._add_stacked_field(
            panel_layout,
            "密码",
            "请输入 FTP 密码",
        )
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self._request_connect)

        panel_layout.addSpacing(14)
        self.error_notice, self.error_label = self._make_notice()
        self.error_notice.hide()
        panel_layout.addWidget(self.error_notice)
        panel_layout.addSpacing(12)

        self.connect_button = QPushButton("连接并继续  →")
        self.connect_button.setObjectName("primaryButton")
        self.connect_button.setMinimumHeight(48)
        self.connect_button.clicked.connect(self._request_connect)
        panel_layout.addWidget(self.connect_button)

        security_note = QLabel("⌁  当前使用标准 FTP 连接，请在公司网络或 VPN 内使用")
        security_note.setObjectName("mutedNote")
        security_note.setStyleSheet("margin-top: 13px;")
        panel_layout.addWidget(security_note)

        outer.addWidget(panel, 1)
        outer.addStretch(1)

        self.host_input.textChanged.connect(
            lambda text: self._emit_field("host", text)
        )
        self.port_input.textChanged.connect(
            lambda text: self._emit_field("port", text)
        )
        self.username_input.textChanged.connect(
            lambda text: self._emit_field("username", text)
        )
        self.password_input.textChanged.connect(
            lambda text: self._emit_field("password", text)
        )
        self.host_input.returnPressed.connect(self._request_connect)
        self.port_input.returnPressed.connect(self._request_connect)
        self.username_input.returnPressed.connect(self._request_connect)

    def _add_field(
        self,
        row: QHBoxLayout,
        label: str,
        placeholder: str,
    ) -> QLineEdit:
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        field_label = QLabel(label)
        field_label.setObjectName("fieldLabel")
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        layout.addWidget(field_label)
        layout.addWidget(field)
        row.addWidget(block, 1)
        return field

    def _add_stacked_field(
        self,
        parent_layout: QVBoxLayout,
        label: str,
        placeholder: str,
    ) -> QLineEdit:
        field_label = QLabel(label)
        field_label.setObjectName("fieldLabel")
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        parent_layout.addWidget(field_label)
        parent_layout.addSpacing(6)
        parent_layout.addWidget(field)
        return field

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

    def _emit_field(self, field: str, value: str) -> None:
        if not self._rendering:
            self.field_changed.emit(field, value)

    def _request_connect(self) -> None:
        if self.connect_button.isEnabled():
            self.connect_requested.emit()

    def render(self, state: WorkflowState) -> None:
        self._rendering = True
        values = {
            self.host_input: state.connection_form.host,
            self.port_input: state.connection_form.port,
            self.username_input: state.connection_form.username,
            self.password_input: state.connection_form.password,
        }
        for widget, value in values.items():
            if widget.text() != value:
                widget.setText(value)
        self._rendering = False

        loading = state.connection_status is AsyncStatus.LOADING
        for widget in (
            self.host_input,
            self.port_input,
            self.username_input,
            self.password_input,
        ):
            widget.setEnabled(not loading)
        self.connect_button.setEnabled(not loading)
        self.connect_button.setText("正在连接…" if loading else "连接并继续  →")

        show_error = bool(state.connection_error)
        self.error_notice.setVisible(show_error)
        self.error_label.setText(state.connection_error)
