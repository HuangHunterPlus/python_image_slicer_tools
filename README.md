# Image Slicer — 图片切图工具

基于 PyQt5 + Pillow 的桌面级图片切割工具，支持可视化框选、网格切分、单图批量导出。

---

## 环境依赖

| 依赖 | 版本要求 |
|------|----------|
| Python | ≥ 3.8 |
| PyQt5 | ≥ 5.15 |
| Pillow | ≥ 8.0 |

安装：

```bash
pip install PyQt5 Pillow
```

---

## 快速开始

```bash
python slicer.py
```

### 操作流程

1. **打开图片** — 点击「打开图片」或 `Ctrl+O`，支持 `png/jpg/jpeg/bmp/tiff/webp`
2. **框选区域** — 在图片上拖拽鼠标画出矩形选区
3. **调整选区** — 选区边角和边中会出现 8 个黄色手柄，可拖拽调整大小或拖动内部移动位置
4. **设置网格** — 右侧面板设置行数 / 列数（1–100），选区上实时显示黄色虚线网格
5. **选择输出目录** — 默认为图片同目录下的 `{图片名}_slices` 文件夹
6. **开始切图** — 点击「开始切图」，按网格将选区内的图片切分为多张 PNG，自动编号

---

## 功能说明

### 选区交互

- **创建选区**：鼠标拖拽（`mousePressEvent` → `mouseMoveEvent` → `mouseReleaseEvent`）
- **调整大小**：拖拽 8 个黄色手柄（四角 + 四边中点）
- **移动位置**：拖拽选区内部
- **最小限制**：选区小于 5×5 px 时自动清除
- **光标反馈**：悬停在不同手柄上自动切换对应方向的双箭头光标

### 坐标映射

由于图片在控件中按比例缩放并居中显示，所有鼠标坐标需在 **控件坐标系** 与 **图片原始坐标系** 之间转换：

```
图片坐标 = (控件坐标 - 偏移量) / 缩放比例
控件坐标 = 图片坐标 × 缩放比例 + 偏移量
```

| 方法 | 功能 |
|------|------|
| `_to_img(wx, wy)` | 控件坐标 → 图片原始坐标 |
| `_from_img(ix, iy)` | 图片原始坐标 → 控件坐标 |
| `_widget_rect(img_rect)` | 图片矩形 → 控件矩形（含缩放+偏移） |

### 选区持久化

选中后的选区以 `select_rect`（`QRect`）存储在图片原始坐标系中，无论窗口如何缩放、滚动，选区位置始终精确对应原图。

### 切图逻辑

1. 在原图上裁取选区范围：`pil_image.crop((x, y, x+w, y+h))`
2. 按 `cols × rows` 网格均匀分割
3. 每块独立保存为 `slice_{行:02d}_{列:02d}.png`
4. 最后一行/列的块自动吸收剩余像素（避免截断）

---

## 代码架构

```
slicer.py
├── ImageLabel(QtWidgets.QLabel)          # 核心画板组件
│   ├── 属性
│   │   ├── origin_pixmap    — 原始 QPixmap
│   │   ├── scale_factor     — 缩放比
│   │   ├── offset_x/y       — 居中偏移
│   │   ├── select_rect      — 选区 (图片坐标)
│   │   ├── rows / cols      — 网格行列数
│   │   └── _drag_*          — 拖拽状态
│   ├── 坐标转换
│   │   ├── _to_img()        — 控件→图片
│   │   ├── _from_img()      — 图片→控件
│   │   └── _widget_rect()   — 图片矩形→控件矩形
│   ├── 手柄系统
│   │   ├── _handle_rects()  — 计算 8 个手柄矩形
│   │   ├── _hit_handle()    — 命中检测
│   │   └── _cursor_for_handle() — 光标映射
│   ├── 事件处理
│   │   ├── mousePressEvent  — 开始拖拽（新建/移动/调整）
│   │   ├── mouseMoveEvent   — 实时更新选区 + 光标反馈
│   │   ├── mouseReleaseEvent — 结束拖拽
│   │   ├── resizeEvent      — 窗口缩放时重新适配
│   │   └── paintEvent       — 绘制选框/网格/手柄
│   └── 信号
│       └── rect_changed(QRect) — 选区变更通知
│
└── SlicerWindow(QMainWindow)            # 主窗口
    ├── 左侧：QScrollArea + ImageLabel
    ├── 右侧：控制面板
    │   ├── 打开图片 / 输出目录
    │   ├── 行数 / 列数 QSpinBox
    │   └── 状态信息 + 切图按钮
    └── 方法
        ├── open_image()       — 文件对话框 + 加载
        ├── select_output()    — 输出目录选择
        ├── on_grid_change()   — 网格参数变更
        ├── on_rect_changed()  — 选区信息更新
        └── export_slices()    — 执行切割导出
```

### 关键数据结构

```python
# 手柄名称 → 位置语义
{
    'tl': 左上角,     'tr': 右上角,
    'bl': 左下角,     'br': 右下角,
    'top': 上边中点,  'bottom': 下边中点,
    'left': 左边中点, 'right': 右边中点,
}

# 拖拽模式
_drag_mode ∈ {'new', 'move', 'resize'}
```

---

## 输出规范

- 格式：PNG（无损）
- 命名：`slice_{行号:02d}_{列号:02d}.png`
  - 行号范围 `01`–`rows`，列号范围 `01`–`cols`
  - 例如 3×4 网格产出：`slice_01_01.png` ~ `slice_03_04.png`
- 目录：默认 `{原图路径}/{文件名}_slices/`

---

## 常见问题

**Q: 支持什么图片格式？**
A: PNG、JPEG、BMP、TIFF、WebP。

**Q: 选区精度如何？**
A: 选区以图片原始像素为单位，不受显示缩放影响。

**Q: 切图后边缘像素会丢失吗？**
A: 最后一行/列会自动吸收剩余像素，不会丢失。
