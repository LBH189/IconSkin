# -*- coding: utf-8 -*-
"""整窗的样式表。

配色只有一处真源：深墨底 + 一层层往上浮的卡片 + 薄荷绿点缀（和启动卡片同一套绿）。
改皮只动这个文件，别在控件里再写内联样式。
"""

QSS = """
/* ---------- 底色 ---------- */
QWidget { background:#0e1117; color:#e7edf5;
          font-family:"Microsoft YaHei UI"; font-size:12px; }
QMainWindow, QDialog { background:qlineargradient(x1:0, y1:0, x2:0.25, y2:1,
                          stop:0 #0b0e13, stop:1 #121821); }
QLabel { background:transparent; }

/* ---------- 字 ---------- */
QLabel#title { font-size:20px; font-weight:700; color:#f2f6fa; letter-spacing:0.2px; }
QLabel#subtitle { color:#8a95a6; font-size:11.5px; }
QLabel#muted { color:#8a95a6; font-size:11px; }
QLabel#cardTitle { font-weight:600; font-size:13px; color:#dfe7f0; }
QLabel#selName { font-size:13.5px; font-weight:600; color:#eaf1f7; }
QLabel#verChip { color:#8fd9b9; background:#15231e; border:1px solid #24453a;
                 border-radius:9px; padding:1px 7px; font-size:10px; }
QLabel#stateChip { color:#9aa6b8; background:#1a212b; border:1px solid #2b3644;
                   border-radius:9px; padding:2px 8px; font-size:10.5px; }
QLabel#statChip { color:#7f8b9d; font-size:10.5px; }
QLabel#dropMain { font-size:12.5px; font-weight:600; color:#e2ebf2; }
QLabel#dropHint { font-size:10.5px; color:#8592a4; }
QLabel#dropPlus { font-size:19px; color:#4fd6a0; }

/* ---------- 面 ---------- */
QFrame#card { background:#161c25; border:1px solid #232c38; border-radius:14px; }
QFrame#statusbar { background:transparent; border-top:1px solid #1e2631; }

/* ---------- 顶部分页：平铺文字 + 绿色下划线 ---------- */
QTabWidget::pane { border:none; background:transparent; }
QTabWidget::tab-bar { alignment:left; }
QTabBar { background:transparent; }
QTabBar::tab { background:transparent; color:#8d99aa; border:none;
               border-bottom:2px solid transparent; padding:8px 15px 7px 15px;
               margin-right:2px; font-weight:600; font-size:12px; }
QTabBar::tab:hover:!selected { color:#cad5e2; }
QTabBar::tab:selected { color:#eff7f2; border-bottom:2px solid #4fd6a0; }

/* ---------- 按钮 ---------- */
QPushButton { background:#1a222c; color:#d6e0eb; border:1px solid #2a3542;
              border-radius:8px; padding:6px 12px; font-weight:600; }
QPushButton:hover { background:#202a35; border-color:#3a4a59; color:#ffffff; }
QPushButton:pressed { background:#171e27; }
QPushButton:focus { border-color:#4fd6a0; }
QPushButton:disabled { color:#5d6778; background:#151a21; border-color:#202833; }

QPushButton#primary { border:1px solid #6fe3b4; color:#062018;
                      background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                      stop:0 #5fe0aa, stop:1 #3cc08c);
                      padding:7px 18px; font-size:12.5px; font-weight:700; }
QPushButton#primary:hover { border-color:#8bf0c9;
                            background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                            stop:0 #70e8b5, stop:1 #46cc97); }
QPushButton#primary:pressed { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                            stop:0 #4ed49d, stop:1 #33b27f); }
QPushButton#primary:disabled { background:#26362f; border-color:#26362f; color:#7e8f88; }

QPushButton#ghost { background:transparent; border:1px solid #2d3947; color:#c3cfdd; }
QPushButton#ghost:hover { background:#1a222c; border-color:#41505f; color:#ffffff; }
QPushButton#ghost:pressed { background:#151c24; }

QPushButton#mini { padding:4px 9px; font-size:11px; font-weight:500;
                   border-radius:8px; background:#19212b; border:1px solid #2a3542; }
QPushButton#mini:hover { background:#212c38; border-color:#3c4c5d; }
QPushButton#mini:checked { color:#8fe0bf; border-color:#3f6d5b; background:#16241f; }

QPushButton#soft { background:#16241f; border:1px solid #3f6d5b; color:#9fe8c9; font-weight:600; }
QPushButton#soft:hover { background:#1b3128; border-color:#4f8f76; color:#c8f5e1; }
QPushButton#soft:pressed { background:#142019; }
QPushButton#soft:disabled { color:#5d6778; background:#151a21; border-color:#202833; }

QPushButton#pvchip { padding:3px 7px; font-size:10.5px; font-weight:500;
                     border-radius:7px; background:#19212b; border:1px solid #2a3542; }
QPushButton#pvchip:hover { background:#212c38; border-color:#3c4c5d; }
QPushButton#pvchip:checked { color:#8fe0bf; border-color:#3f6d5b; background:#16241f; }

QPushButton#link { background:transparent; border:none; color:#7fd9b4;
                   padding:4px 7px; font-weight:500; }
QPushButton#link:hover { color:#a5efcd; }
QPushButton#link:checked { color:#a5efcd; }

/* ---------- 输入 ---------- */
QLineEdit, QComboBox { background:#12171f; color:#e3eaf4; border:1px solid #28323f;
                       border-radius:9px; padding:5px 10px;
                       selection-background-color:#2a4d40; selection-color:#ffffff; }
QLineEdit:hover, QComboBox:hover { border-color:#364352; }
QLineEdit:focus, QComboBox:focus { border-color:#4fd6a0; background:#151b23; }
QLineEdit { placeholder-text-color:#6f7b8d; }
QComboBox::drop-down { border:none; width:18px; }
QComboBox::down-arrow { width:0; height:0; }
QComboBox QAbstractItemView { background:#181f29; border:1px solid #2c3744; border-radius:10px;
                              padding:4px; outline:none;
                              selection-background-color:#1f3a31; selection-color:#ffffff; }

/* ---------- 表格 ---------- */
QTableWidget { background:#12171f; border:1px solid #222b36; border-radius:12px;
               gridline-color:transparent; outline:none;
               selection-background-color:#1b322b; selection-color:#ffffff; }
QTableWidget::item { padding:3px 8px; border:none; }
QTableWidget::item:hover { background:#18212b; }
QTableWidget::item:selected { background:#1b322b; color:#ffffff; }
QHeaderView::section { background:#12171f; color:#8591a3; padding:8px 8px 6px 0px;
                       border:none; border-bottom:1px solid #242e39; font-weight:600; font-size:11px; }
QTableCornerButton::section { background:#12171f; border:none; }

/* ---------- 日志 ---------- */
QPlainTextEdit { background:#0d1116; border:1px solid #1f2833; border-radius:12px;
                 color:#8494a9; font-family:Consolas; font-size:10.5px; padding:6px 10px;
                 selection-background-color:#29443a; }
QProgressBar { background:#161d26; border:none; border-radius:2px; text-align:center;
               color:transparent; max-height:4px; }
QProgressBar::chunk { border-radius:2px;
                      background:qlineargradient(x1:0, y1:0, x2:1, y2:0,
                      stop:0 #3cc08c, stop:1 #6fe3b4); }

/* ---------- 滑杆 / 单选 / 复选 ---------- */
QSlider::groove:horizontal { height:4px; background:#202a35; border-radius:2px; }
QSlider::sub-page:horizontal { background:#3cc08c; border-radius:2px; }
QSlider::handle:horizontal { width:14px; margin:-5px 0; background:#7fe6bd; border-radius:7px; }
QSlider::handle:horizontal:hover { background:#a2f2d3; }
QSlider::groove:horizontal:disabled { background:#1a222c; }
QSlider::handle:horizontal:disabled { background:#39445a; }

QRadioButton { background:transparent; padding:2px 0; spacing:8px; }
QRadioButton::indicator { width:16px; height:16px; border-radius:8px;
                          border:1px solid #3a4657; background:#12171f; }
QRadioButton::indicator:hover { border-color:#55667b; }
QRadioButton::indicator:checked { border:1px solid #7fe6bd;
                                  background:qradialgradient(cx:0.5, cy:0.5, radius:0.5,
                                  stop:0 #7fe6bd, stop:1 #3cc08c); }
QRadioButton:disabled { color:#5d6778; }
QRadioButton::indicator:disabled { border-color:#2a333f; }

QCheckBox { background:transparent; padding:4px 0; spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border-radius:5px;
                       border:1px solid #3a4657; background:#12171f; }
QCheckBox::indicator:hover { border-color:#55667b; }
QCheckBox::indicator:checked { border:1px solid #7fe6bd;
                               background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                               stop:0 #7fe6bd, stop:1 #3cc08c); }
QCheckBox:disabled { color:#5d6778; }

/* ---------- 滚动 ---------- */
QScrollArea { background:transparent; border:none; }
QScrollArea > QWidget > QWidget { background:transparent; }
QScrollBar:vertical { background:transparent; width:8px; margin:2px; }
QScrollBar::handle:vertical { background:#2a3441; border-radius:4px; min-height:36px; }
QScrollBar::handle:vertical:hover { background:#3a4759; }
QScrollBar::add-line, QScrollBar::sub-line { height:0; }
QScrollBar:horizontal { background:transparent; height:8px; margin:2px; }
QScrollBar::handle:horizontal { background:#2a3441; border-radius:4px; min-width:36px; }
QScrollBar::handle:horizontal:hover { background:#3a4759; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; }

QListWidget { background:#12171f; border:1px solid #222b36; border-radius:12px;
              padding:4px; outline:none; }
QListWidget::item { padding:7px 10px; border-radius:8px; color:#c2cdda; }
QListWidget::item:hover { background:#18212b; }
QListWidget::item:selected { background:#1b322b; color:#ffffff; }

/* ---------- 图标墙 ---------- */
QListWidget#icongrid { background:#12171f; border:1px solid #222b36; border-radius:14px;
                       padding:10px; outline:none; font-size:11px; }
QListWidget#icongrid::item { padding:6px 3px; border-radius:10px; color:#c2cdda;
                             border:1px solid transparent; }
QListWidget#icongrid::item:hover { background:#1a222c; border-color:#2b3846; color:#f2f6fa; }
QListWidget#icongrid::item:selected { background:#16302a; border-color:#4fd6a0; color:#ffffff; }

QFrame#tileslot { background:#18202a; border:1px solid #232c38; border-radius:10px; }
QFrame#tilebtn { background:#18202a; border:1px solid #232c38; border-radius:10px; }
QFrame#tilebtn:hover { background:#202a35; border-color:#4fd6a0; }
QLabel#tilecap { color:#8a95a6; font-size:11px; }

/* ---------- 拖图区 ---------- */
QFrame#upload { background:#111820; border:1px dashed #34444f; border-radius:12px; }
QFrame#upload:hover { background:#15221d; border-color:#4f8f76; }

/* ---------- 菜单 / 弹窗 ---------- */
QMenu { background:#181f29; border:1px solid #2c3744; border-radius:10px; padding:5px; }
QMenu::item { padding:6px 20px 6px 12px; border-radius:7px; color:#d8e1ee; }
QMenu::item:selected { background:#1f3a31; color:#ffffff; }
QMenu::separator { height:1px; background:#28323f; margin:5px 8px; }

QMessageBox { background:#11161d; }
QMessageBox QLabel { color:#e2e9f3; }
QTextEdit, QTextBrowser { background:#10151b; border:1px solid #222b36; border-radius:12px;
                          color:#aab6cc; }
QToolTip { background:#1a222c; color:#e3eaf4; border:1px solid #35424f;
           border-radius:8px; padding:6px 9px; }
"""
