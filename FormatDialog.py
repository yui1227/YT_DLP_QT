from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class FormatDialog(QDialog):
    """以表格分欄列出可選的格式，取代在儲存格裡塞多欄文字的下拉選單"""

    KEY_ROLE = Qt.ItemDataRole.UserRole

    def __init__(
        self,
        title: str,
        headers: list[str],
        presets: list[tuple[str, str]],
        rows: list[tuple[str, list[str]]],
        current_key: str,
        parent=None,
    ):
        super(FormatDialog, self).__init__(parent)
        self.setObjectName("FormatDialog")
        self.setWindowTitle("選擇格式")
        # 預設 1200x640，但不超過螢幕可用範圍的 90%（Windows 高縮放比例時避免超出畫面）
        screen = parent.screen() if parent is not None else QGuiApplication.primaryScreen()
        available = screen.availableGeometry()
        self.resize(min(1200, int(available.width() * 0.9)),
                    min(640, int(available.height() * 0.9)))

        label = QLabel(title, self)
        label.setWordWrap(True)

        self.table = QTableWidget(len(presets) + len(rows), len(headers), self)
        self.table.setHorizontalHeaderLabels(headers)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)

        for offset, (key, cells) in enumerate(rows):
            row = len(presets) + offset
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setData(self.KEY_ROLE, key)
                self.table.setItem(row, col, item)

        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft)
        # 先依格式列的內容算欄寬，再放橫跨所有欄位的預設選項，避免第一欄被長說明文字撐寬
        self.table.resizeColumnsToContents()

        # 預設選項（best、僅音訊/僅影片）放最上面，說明文字橫跨所有欄位
        for row, (key, text) in enumerate(presets):
            item = QTableWidgetItem(text)
            item.setData(self.KEY_ROLE, key)
            self.table.setItem(row, 0, item)
            self.table.setSpan(row, 0, 1, len(headers))
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(self.KEY_ROLE) == current_key:
                self.table.selectRow(row)
                self.table.scrollToItem(self.table.item(row, 0))
                break

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("確定")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.table.cellDoubleClicked.connect(lambda *_: self.accept())

        layout = QVBoxLayout(self)
        layout.addWidget(label)
        layout.addWidget(self.table)
        layout.addWidget(buttons)

    def selected_key(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        return self.table.item(row, 0).data(self.KEY_ROLE)
