from functools import partial
from typing import List, Tuple
from log import log
from PySide6.QtGui import QAction, Qt
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)

import common
import data_loader
from os_utils import get_region_from_game
import sys

class RegionWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Region Editor")

        self.build_ui()
        self.setMinimumSize(475, 300)
        self.resize(475, 700)
        self.positions: List[Tuple[str, common.Rect | None]] = []
        self.reset_positions()

        self.update_table()
        self.table.itemChanged.connect(self.update_names)

    def build_ui(self):
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("File")

        new_action = QAction("New", self)
        new_action.triggered.connect(self.new)
        file_menu.addAction(new_action)
        
        new_action = QAction("Save", self)
        new_action.triggered.connect(self.save)
        file_menu.addAction(new_action)

        new_action = QAction("Reset", self)
        new_action.triggered.connect(self.reset_positions)
        file_menu.addAction(new_action)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([
            "BBox Name",
            "BBox Dimensions",
            ""
        ])

        self.table.horizontalHeader().setSectionResizeMode(
            1,
            QHeaderView.Stretch, # pyright: ignore[reportAttributeAccessIssue]
        )

        self.table.setSelectionBehavior(QTableWidget.SelectRows) # pyright: ignore[reportAttributeAccessIssue]
        self.table.itemSelectionChanged.connect(self.selection_changed)

        layout.addWidget(self.table)

        row_actions = QHBoxLayout()
        
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self.add_region)
        
        self.delete_button = QPushButton("Delete")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.delete_selected)

        row_actions.addWidget(self.add_button)
        row_actions.addWidget(self.delete_button)

        layout.addLayout(row_actions)

    def add_region(self):
        self.positions.append(("", None))
        self.update_table()

    def edit_region(self, row: int):
        raw_region = get_region_from_game()
        new_region = common.JSONDecoder.decode(raw_region)
        self.positions[row] = (self.positions[row][0], new_region)
        self.update_table()

    def reset_positions(self):
        self.positions = list(data_loader.positions.items())
        self.update_table()

    def update_names(self):
        for i in range(self.table.rowCount()):
            cell = self.table.item(i, 0)
            if cell is not None:
                self.positions[i] = (cell.text(), self.positions[i][1])
            else:
                self.positions[i] = ("No cell found here???", self.positions[i][1])

    def update_table(self):
        self.table.setRowCount(0)

        for name, bbox in self.positions:
            row = self.table.rowCount()
            self.table.insertRow(row)

            self.table.setItem(row, 0, QTableWidgetItem(name))
            string = str(bbox) if bbox is not None else ""
            self.table.setCellWidget(
                row,
                1,
                QLabel(string),
            )
            edit_button = QPushButton("Select")
            edit_button.clicked.connect(partial(self.edit_region, row))
            self.table.setCellWidget(
                row,
                2,
                edit_button
            )

    def selection_changed(self):
        self.delete_button.setEnabled(
            len(self.table.selectionModel().selectedRows()) >= 1
        )

    def delete_selected(self):
        for index in reversed(self.table.selectionModel().selectedRows()):
            cell = self.table.item(index.row(), 0)
            if cell is None:
                log.error(f"Trying to index table at row {index.row()}, column 0 failed!")
            else:
                self.positions = [value for i, value in enumerate(self.positions) if i != index.row()]
        self.update_table()
    
    def new(self):
        self.positions.clear()
        self.update_table()

    def save(self):
        data_loader.positions.clear()
        for name, value in self.positions:
            if (value != None):
                data_loader.positions[name] = value
        data_loader.save_positions()

if __name__ == "__main__":
    data_loader.load_positions()

    app = QApplication(sys.argv)

    regionWindow = RegionWindow()
    regionWindow.show()

    exit(app.exec())