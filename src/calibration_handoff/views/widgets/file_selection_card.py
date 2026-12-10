from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from calibration_handoff.models.domain import SelectedEntry, SelectedEntryKind


class FileSelectionCard(QFrame):
    pick_files_requested = Signal()
    pick_folder_requested = Signal()
    remove_requested = Signal(str)

    def __init__(
        self,
        title: str,
        description: str,
        *,
        preview: bool = False,
    ) -> None:
        super().__init__()
        self.setObjectName("fileCard")
        self._preview = preview
        self._entries: tuple[SelectedEntry, ...] = ()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 13, 14, 13)
        root.setSpacing(9)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(1)
        title_label = QLabel(title)
        title_label.setObjectName("fileCardTitle")
        description_label = QLabel(description)
        description_label.setObjectName("fileCardDescription")
        title_block.addWidget(title_label)
        title_block.addWidget(description_label)
        self.count_label = QLabel("0")
        self.count_label.setObjectName("fileCount")
        self.count_label.hide()
        header.addLayout(title_block)
        header.addStretch(1)
        header.addWidget(self.count_label)
        root.addLayout(header)

        picker = QFrame()
        picker.setObjectName("pickerZone")
        picker_layout = QHBoxLayout(picker)
        picker_layout.setContentsMargins(9, 8, 9, 8)
        picker_layout.setSpacing(8)
        icon = QLabel("▣" if preview else "▤")
        icon.setObjectName("pickerIcon")
        copy = QVBoxLayout()
        copy.setSpacing(1)
        self.picker_title = QLabel("添加 Preview" if preview else "添加素材")
        self.picker_title.setObjectName("pickerTitle")
        hint = QLabel(
            "仅支持 MOV / MP4"
            if preview
            else "支持多个文件或整个文件夹"
        )
        hint.setObjectName("pickerHint")
        copy.addWidget(self.picker_title)
        copy.addWidget(hint)
        picker_layout.addWidget(icon)
        picker_layout.addLayout(copy, 1)

        if not preview:
            self.folder_button = QPushButton("文件夹")
            self.folder_button.setObjectName("smallButton")
            self.folder_button.clicked.connect(self.pick_folder_requested.emit)
            picker_layout.addWidget(self.folder_button)
        else:
            self.folder_button = None

        self.pick_button = QPushButton("选择文件")
        self.pick_button.setObjectName("darkButton")
        self.pick_button.clicked.connect(self.pick_files_requested.emit)
        picker_layout.addWidget(self.pick_button)
        root.addWidget(picker)

        self.entries_container = QVBoxLayout()
        self.entries_container.setContentsMargins(0, 0, 0, 0)
        self.entries_container.setSpacing(0)
        root.addLayout(self.entries_container)

    def _clear_rows(self) -> None:
        while self.entries_container.count():
            item = self.entries_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def set_entries(self, entries: Iterable[SelectedEntry]) -> None:
        entries = tuple(entries)
        if entries == self._entries:
            return
        self._entries = entries
        self._clear_rows()
        self.count_label.setText(str(len(entries)))
        self.count_label.setVisible(bool(entries))

        for entry in entries:
            row = QFrame()
            row.setObjectName("fileRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(3, 5, 3, 5)
            row_layout.setSpacing(7)
            icon = QLabel("▣" if entry.kind is SelectedEntryKind.DIRECTORY else "▤")
            icon.setStyleSheet("color: #74847c; font-size: 11px;")
            text = QVBoxLayout()
            text.setSpacing(0)
            name = QLabel(entry.name)
            name.setObjectName("fileName")
            path = QLabel(entry.path)
            path.setObjectName("filePath")
            path.setToolTip(entry.path)
            path.setMaximumWidth(270)
            text.addWidget(name)
            text.addWidget(path)
            remove = QPushButton("×")
            remove.setObjectName("removeButton")
            remove.setToolTip(f"移除 {entry.name}")
            remove.clicked.connect(
                lambda _checked=False, path=entry.path: self.remove_requested.emit(path)
            )
            row_layout.addWidget(icon)
            row_layout.addLayout(text, 1)
            row_layout.addWidget(remove)
            self.entries_container.addWidget(row)

    def set_disabled(self, disabled: bool) -> None:
        self.pick_button.setEnabled(not disabled)
        if self.folder_button is not None:
            self.folder_button.setEnabled(not disabled)
        for index in range(self.entries_container.count()):
            item = self.entries_container.itemAt(index)
            row = item.widget()
            if row:
                button = row.findChild(QPushButton, "removeButton")
                if button:
                    button.setEnabled(not disabled)
