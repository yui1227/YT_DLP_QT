from PySide6.QtCore import (
    QEvent,
    SIGNAL,
    Qt,
)
from PySide6.QtWidgets import (
    QDialog,
    QStyledItemDelegate,
    QLineEdit,
)

from DownloadItem import DownloadItem
from FormatDialog import FormatDialog

TITLE, URL, VCODEC, ACODEC, STATUS, PROGRESS, ETA, SPEED, OUTPUT_FILENAME, ISLIVE = range(
    10)

VIDEO_HEADERS = ["格式", "檔案大小", "FPS", "副檔名", "視訊編碼", "備註"]
AUDIO_HEADERS = ["格式", "檔案大小", "副檔名", "音訊編碼", "備註"]


class DownloadTableDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super(DownloadTableDelegate, self).__init__(parent)

    def commitAndCloseEditor(self, str):
        editor = self.sender()
        if isinstance(editor, QLineEdit):
            self.emit(SIGNAL("commitData(QWidget*)"), editor)
            self.emit(SIGNAL("closeEditor(QWidget*)"), editor)

    def editorEvent(self, event, model, option, index):
        # 影片/音訊格式改成雙擊後跳出對話框選擇，不在儲存格裡放下拉選單
        if (
            index.column() in (VCODEC, ACODEC)
            and event.type() == QEvent.Type.MouseButtonDblClick
        ):
            self.openFormatDialog(model, index, option.widget)
            return True
        return QStyledItemDelegate.editorEvent(self, event, model, option, index)

    def openFormatDialog(self, model, index, parent=None):
        data: DownloadItem = model._data[index.row()]
        if index.column() == VCODEC:
            dialog = FormatDialog(
                f"選擇影片格式：{data.Title}", VIDEO_HEADERS,
                data.vfPresets, data.vfRows, data.SelectedVideoFormat, parent)
        else:
            dialog = FormatDialog(
                f"選擇音訊格式：{data.Title}", AUDIO_HEADERS,
                data.afPresets, data.afRows, data.SelectedAudioFormat, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            key = dialog.selected_key()
            if key is not None:
                model.setData(index, key)

    def setModelData(self, editor, model, index):
        if index.column() == OUTPUT_FILENAME:
            model.setData(index, editor.text())
        else:
            QStyledItemDelegate.setModelData(self, editor, model, index)

    def setEditorData(self, editor, index):
        if index.column() == OUTPUT_FILENAME:
            editor.setText(index.model().data(index, Qt.ItemDataRole.DisplayRole))
        else:
            QStyledItemDelegate.setEditorData(self, editor, index)

    def updateEditorGeometry(self, editor, option, index):
        # 預設會扣掉 QTableView::item 的 padding，列高不夠時編輯器會被壓成一條線，
        # 改成讓編輯器佔滿整個儲存格
        if index.column() == OUTPUT_FILENAME:
            editor.setGeometry(option.rect)
        else:
            QStyledItemDelegate.updateEditorGeometry(self, editor, option, index)

    def createEditor(self, parent, option, index):
        if index.column() == OUTPUT_FILENAME:
            textEditor = QLineEdit(parent)
            self.connect(
                textEditor,
                SIGNAL("textEdited(QString&)"),
                self.commitAndCloseEditor,
            )
            return textEditor
        else:
            return QStyledItemDelegate.createEditor(self, parent, option, index)
