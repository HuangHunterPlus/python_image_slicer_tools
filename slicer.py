import sys
import os
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QFileDialog, QScrollArea,
    QMessageBox, QStatusBar, QSplitter, QFrame
)
from PyQt5.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt5.QtGui import QPixmap, QPainter, QPen, QColor, QImage, QIcon
from PIL import Image


class ImageLabel(QLabel):
    rect_changed = pyqtSignal(QRect)
    HANDLE_SIZE = 8

    def __init__(self):
        super().__init__()
        self.origin_pixmap = None
        self.scale_factor = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.select_rect = None
        self.rows = 1
        self.cols = 1

        self._dragging = False
        self._drag_mode = None  # 'new', 'move', 'resize'
        self._drag_handle = None
        self._drag_start_widget = None
        self._drag_start_rect = None

        self.setMouseTracking(True)
        self.setMinimumSize(400, 300)
        self.setStyleSheet("background-color: #2b2b2b;")
        self.setAlignment(Qt.AlignCenter)

    # -- helpers ---------------------------------------------------------------

    def set_image(self, path):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return False
        self.origin_pixmap = pixmap
        self.select_rect = None
        self.fit_to_widget()
        return True

    def fit_to_widget(self):
        if self.origin_pixmap is None:
            return
        ws = self.size()
        ps = self.origin_pixmap.size()
        if ps.width() == 0 or ps.height() == 0:
            return
        self.scale_factor = min(ws.width() / ps.width(), ws.height() / ps.height())
        scaled = self.origin_pixmap.scaled(
            int(ps.width() * self.scale_factor),
            int(ps.height() * self.scale_factor),
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self.offset_x = (ws.width() - scaled.width()) // 2
        self.offset_y = (ws.height() - scaled.height()) // 2
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_to_widget()

    def _to_img(self, wx, wy):
        if self.origin_pixmap is None:
            return None
        return QPoint(int((wx - self.offset_x) / self.scale_factor),
                      int((wy - self.offset_y) / self.scale_factor))

    def _from_img(self, ix, iy):
        return QPoint(int(ix * self.scale_factor + self.offset_x),
                      int(iy * self.scale_factor + self.offset_y))

    def _widget_rect(self, img_rect):
        tl = self._from_img(img_rect.x(), img_rect.y())
        br = self._from_img(img_rect.x() + img_rect.width(),
                            img_rect.y() + img_rect.height())
        return QRect(tl, br)

    def _handle_rects(self, wr):
        hs = self.HANDLE_SIZE
        hh = hs // 2
        x, y, w, h = wr.x(), wr.y(), wr.width(), wr.height()
        return {
            'tl': QRect(x - hh, y - hh, hs, hs),
            'tr': QRect(x + w - hh, y - hh, hs, hs),
            'bl': QRect(x - hh, y + h - hh, hs, hs),
            'br': QRect(x + w - hh, y + h - hh, hs, hs),
            'top': QRect(x + w // 4, y - hh, w // 2, hs),
            'bottom': QRect(x + w // 4, y + h - hh, w // 2, hs),
            'left': QRect(x - hh, y + h // 4, hs, h // 2),
            'right': QRect(x + w - hh, y + h // 4, hs, h // 2),
        }

    def _hit_handle(self, pos):
        if self.select_rect is None:
            return None
        wr = self._widget_rect(self.select_rect)
        for name, hr in self._handle_rects(wr).items():
            if hr.contains(pos):
                return name
        return None

    def _inside_rect(self, pos):
        if self.select_rect is None:
            return False
        wr = self._widget_rect(self.select_rect)
        return wr.contains(pos)

    def _cursor_for_handle(self, handle):
        return {
            'tl': Qt.SizeFDiagCursor, 'br': Qt.SizeFDiagCursor,
            'tr': Qt.SizeBDiagCursor, 'bl': Qt.SizeBDiagCursor,
            'top': Qt.SizeVerCursor, 'bottom': Qt.SizeVerCursor,
            'left': Qt.SizeHorCursor, 'right': Qt.SizeHorCursor,
        }.get(handle)

    # -- mouse ----------------------------------------------------------------

    def mousePressEvent(self, event):
        if self.origin_pixmap is None or event.button() != Qt.LeftButton:
            return
        pos = event.pos()
        handle = self._hit_handle(pos)
        if handle:
            self._drag_mode = 'resize'
            self._drag_handle = handle
        elif self._inside_rect(pos):
            self._drag_mode = 'move'
        else:
            self._drag_mode = 'new'
            self.select_rect = None
            self.rect_changed.emit(QRect())
        self._dragging = True
        self._drag_start_widget = pos
        if self.select_rect:
            self._drag_start_rect = QRect(self.select_rect)

    def mouseMoveEvent(self, event):
        if self.origin_pixmap is None:
            return
        pos = event.pos()

        if self._dragging and event.buttons() & Qt.LeftButton:
            dx = pos.x() - self._drag_start_widget.x()
            dy = pos.y() - self._drag_start_widget.y()
            dix = int(dx / self.scale_factor)
            diy = int(dy / self.scale_factor)

            if self._drag_mode == 'new':
                p1 = self._to_img(self._drag_start_widget.x(), self._drag_start_widget.y())
                p2 = self._to_img(pos.x(), pos.y())
                if p1 and p2:
                    x = min(p1.x(), p2.x())
                    y = min(p1.y(), p2.y())
                    w = abs(p1.x() - p2.x())
                    h = abs(p1.y() - p2.y())
                    self.select_rect = QRect(x, y, w, h)
                    self.rect_changed.emit(self.select_rect)

            elif self._drag_mode == 'move':
                r = self._drag_start_rect
                self.select_rect = QRect(r.x() + dix, r.y() + diy, r.width(), r.height())
                self.rect_changed.emit(self.select_rect)

            elif self._drag_mode == 'resize':
                r = QRect(self._drag_start_rect)
                h = self._drag_handle
                if h in ('tl', 'left', 'top', 'tr', 'bl'):
                    if h in ('tl', 'left', 'bl'):
                        r.setX(min(r.right() - 10, r.x() + dix))
                    if h in ('tl', 'top', 'tr'):
                        r.setY(min(r.bottom() - 10, r.y() + diy))
                if h in ('tr', 'right', 'br', 'tl', 'bl'):
                    if h in ('tr', 'right', 'br'):
                        r.setWidth(max(10, r.width() + dix))
                if h in ('bl', 'bottom', 'br', 'tl', 'tr'):
                    if h in ('bl', 'bottom', 'br'):
                        r.setHeight(max(10, r.height() + diy))
                self.select_rect = r.normalized()
                self.rect_changed.emit(self.select_rect)

            self.update()

        else:
            # update cursor
            handle = self._hit_handle(pos)
            cursor = self._cursor_for_handle(handle) if handle else (
                Qt.SizeAllCursor if self._inside_rect(pos) else Qt.ArrowCursor)
            self.setCursor(cursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._drag_mode = None
            self._drag_handle = None
            self._drag_start_widget = None
            self._drag_start_rect = None
            if self.select_rect and (self.select_rect.width() < 5 or self.select_rect.height() < 5):
                self.select_rect = None
                self.rect_changed.emit(QRect())
            self.update()

    # -- paint ----------------------------------------------------------------

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.origin_pixmap is None:
            return
        painter = QPainter(self)

        if self.select_rect:
            wr = self._widget_rect(self.select_rect)
            pen = QPen(QColor(255, 255, 0), 2)
            painter.setPen(pen)
            painter.drawRect(wr)

            # grid
            if self.rows > 1 or self.cols > 1:
                pen_g = QPen(QColor(255, 255, 0, 160), 1, Qt.DashLine)
                painter.setPen(pen_g)
                cw = wr.width() / self.cols
                ch = wr.height() / self.rows
                for c in range(1, self.cols):
                    x = wr.x() + int(c * cw)
                    painter.drawLine(x, wr.y(), x, wr.y() + wr.height())
                for r in range(1, self.rows):
                    y = wr.y() + int(r * ch)
                    painter.drawLine(wr.x(), y, wr.x() + wr.width(), y)

            # handles
            hpen = QPen(QColor(255, 255, 0), 1)
            hbrush = QColor(255, 255, 0)
            painter.setPen(hpen)
            painter.setBrush(hbrush)
            for hr in self._handle_rects(wr).values():
                painter.drawRect(hr)
            painter.setBrush(Qt.NoBrush)

        painter.end()


class SlicerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.image_path = None
        self.output_dir = None
        self.init_ui()
        self.setWindowTitle("图片切图工具 — Image Slicer")
        self.resize(1100, 750)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # === Left: image area ===
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignCenter)
        self.image_label = ImageLabel()
        self.scroll.setWidget(self.image_label)
        left_layout.addWidget(self.scroll)

        # === Right: control panel ===
        right_panel = QFrame()
        right_panel.setFixedWidth(240)
        right_panel.setStyleSheet("QFrame { background: #3c3c3c; border-left: 1px solid #555; }")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(12)

        title = QLabel("切图控制")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #fff; padding: 8px;")
        right_layout.addWidget(title)

        # Open button
        self.btn_open = QPushButton("📁 打开图片")
        self.btn_open.setStyleSheet(self._btn_style("#4a9eff"))
        self.btn_open.clicked.connect(self.open_image)
        right_layout.addWidget(self.btn_open)

        # Divider
        right_layout.addWidget(self._divider())

        # Row/Column settings
        right_layout.addWidget(QLabel("行数 (Rows):"))
        self.spin_rows = QSpinBox()
        self.spin_rows.setRange(1, 100)
        self.spin_rows.setValue(1)
        self.spin_rows.valueChanged.connect(self.on_grid_change)
        right_layout.addWidget(self.spin_rows)

        right_layout.addWidget(QLabel("列数 (Cols):"))
        self.spin_cols = QSpinBox()
        self.spin_cols.setRange(1, 100)
        self.spin_cols.setValue(1)
        self.spin_cols.valueChanged.connect(self.on_grid_change)
        right_layout.addWidget(self.spin_cols)

        # Info display
        self.info_label = QLabel("选择区域后显示尺寸")
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("color: #aaa; padding: 4px;")
        right_layout.addWidget(self.info_label)

        self.image_label.rect_changed.connect(self.on_rect_changed)

        # Divider
        right_layout.addWidget(self._divider())

        # Output directory
        self.btn_output = QPushButton("📂 输出目录")
        self.btn_output.setStyleSheet(self._btn_style("#6c757d"))
        self.btn_output.clicked.connect(self.select_output)
        right_layout.addWidget(self.btn_output)

        self.output_label = QLabel("未选择")
        self.output_label.setWordWrap(True)
        self.output_label.setStyleSheet("color: #aaa; font-size: 12px;")
        right_layout.addWidget(self.output_label)

        # Export button
        self.btn_export = QPushButton("✂️ 开始切图")
        self.btn_export.setStyleSheet(self._btn_style("#28a745"))
        self.btn_export.clicked.connect(self.export_slices)
        right_layout.addWidget(self.btn_export)

        right_layout.addStretch()

        main_layout.addWidget(left_widget)
        main_layout.addWidget(right_panel)

        # Status bar
        self.status = QStatusBar()
        self.status.setStyleSheet("background: #2b2b2b; color: #ccc;")
        self.setStatusBar(self.status)
        self.status.showMessage("打开一张图片开始切图")

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background: {color}; color: white; border: none;
                padding: 8px 16px; border-radius: 4px;
                font-size: 13px; font-weight: bold;
            }}
            QPushButton:hover {{
                background: {self._lighten(color)};
            }}
            QPushButton:pressed {{
                background: {self._darken(color)};
            }}
        """

    @staticmethod
    def _lighten(c):
        r = min(255, int(c[1:3], 16) + 30)
        g = min(255, int(c[3:5], 16) + 30)
        b = min(255, int(c[5:7], 16) + 30)
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def _darken(c):
        r = max(0, int(c[1:3], 16) - 30)
        g = max(0, int(c[3:5], 16) - 30)
        b = max(0, int(c[5:7], 16) - 30)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _divider(self):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #555;")
        return line

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff *.webp)"
        )
        if not path:
            return
        if self.image_label.set_image(path):
            self.image_path = path
            base = os.path.splitext(os.path.basename(path))[0]
            default_out = os.path.join(os.path.dirname(path), f"{base}_slices")
            self.output_dir = default_out
            self.output_label.setText(f"默认: {default_out}")
            self.status.showMessage(f"已加载: {os.path.basename(path)}  ({self.image_label.origin_pixmap.width()}×{self.image_label.origin_pixmap.height()}px)")
            self.info_label.setText("请在图片上拖拽选择切图区域")
        else:
            QMessageBox.warning(self, "错误", "无法加载该图片")

    def select_output(self):
        d = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if d:
            self.output_dir = d
            self.output_label.setText(d)

    def on_grid_change(self):
        rows = self.spin_rows.value()
        cols = self.spin_cols.value()
        self.image_label.rows = rows
        self.image_label.cols = cols
        self.image_label.update()
        if self.image_label.select_rect:
            self.on_rect_changed(self.image_label.select_rect)

    def on_rect_changed(self, rect):
        if rect is None or rect.isNull() or rect.width() == 0 or rect.height() == 0:
            self.info_label.setText("请在图片上拖拽选择切图区域")
            return
        rows = self.spin_rows.value()
        cols = self.spin_cols.value()
        cw = rect.width() // cols
        ch = rect.height() // rows
        self.info_label.setText(
            f"区域: {rect.width()}×{rect.height()}px\n  "
            f"网格: {cols}×{rows}\n  "
            f"每块 ≈ {cw}×{ch}px"
        )

    def export_slices(self):
        if self.image_path is None:
            QMessageBox.warning(self, "提示", "请先打开一张图片")
            return
        if self.image_label.select_rect is None:
            QMessageBox.warning(self, "提示", "请在图片上拖拽选择切图区域")
            return
        if self.output_dir is None:
            QMessageBox.warning(self, "提示", "请选择输出目录")
            return

        rect = self.image_label.select_rect
        rows = self.spin_rows.value()
        cols = self.spin_cols.value()

        try:
            os.makedirs(self.output_dir, exist_ok=True)
            pil_image = Image.open(self.image_path)
            x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
            crop = pil_image.crop((x, y, x + w, y + h))
            cell_w = w // cols
            cell_h = h // rows
            self.status.showMessage("正在切图...")
            QApplication.processEvents()

            count = 0
            for r in range(rows):
                for c in range(cols):
                    left = c * cell_w
                    top = r * cell_h
                    right = left + cell_w if c < cols - 1 else w
                    bottom = top + cell_h if r < rows - 1 else h
                    tile = crop.crop((left, top, right, bottom))
                    name = f"slice_{r+1:02d}_{c+1:02d}.png"
                    tile.save(os.path.join(self.output_dir, name), "PNG")
                    count += 1

            self.status.showMessage(f"✅ 切图完成！共 {count} 张，保存至: {self.output_dir}")
            QMessageBox.information(
                self, "完成",
                f"成功切出 {count} 张图片！\n保存至: {self.output_dir}"
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"切图失败: {str(e)}")
            self.status.showMessage("切图失败")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = SlicerWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
