# -*- coding: utf-8 -*-
"""整窗的样式表。

颜色、圆角、按钮三级层次、表格/日志/滚动条都在这一处，改皮只动这个文件，
别在各自的控件里再写内联样式。
"""

QSS = """
/* 底色：整体深色，卡片浮一层，层次靠 surface / border 区分（亚克力在 Qt 里没有原生模糊，
   用"多层半透表面 + 细描边"做出同样的分层感） */
QWidget { background:#111419; color:#e9eefb; font-family:"Microsoft YaHei UI"; font-size:11.5px; }
QMainWindow, QDialog { background:qlineargradient(x1:0, y1:0, x2:0.2, y2:1,
                          stop:0 #0e1117, stop:1 #161c27); }
QLabel { background:transparent; }
QLabel#title { font-size:17px; font-weight:700; color:#f4f7ff; letter-spacing:0.3px; }
QLabel#subtitle { color:#8691a8; font-size:11px; }
QLabel#muted { color:#7d889e; }
QLabel#cardTitle { font-weight:600; font-size:12px; color:#dfe6f5; }
QLabel#dropMain { font-size:12px; color:#cfd8ea; background:transparent; }
QLabel#dropHint { font-size:10px; color:#7d889e; background:transparent; }
QFrame#card { background:#191f2a; border:1px solid #262f3e; border-radius:11px; }
QFrame#hline { background:#262f3e; max-height:1px; border:none; }

/* 顶部分页：做成胶囊形分段控件 */
QTabWidget::pane { border:none; background:transparent; top:-1px; }
QTabWidget::tab-bar { alignment:left; }
QTabBar { background:transparent; }
QTabBar::tab { background:#161c26; color:#8b96ad; border:1px solid #232c3b;
               border-bottom:none; border-top-left-radius:8px; border-top-right-radius:8px;
               padding:5px 12px; margin-right:4px; font-weight:600; }
QTabBar::tab:hover:!selected { background:#1a212c; color:#c6d1e6; }
QTabBar::tab:selected { background:#1d242f; color:#eef3ff; border-color:#2e3a4d;
                        border-bottom:2px solid #5b8cff; }

/* 按钮：三级层次（主 / 次 / 迷你） */
QPushButton { background:#1d2431; color:#dbe4f5; border:1px solid #2c3747;
              border-radius:7px; padding:5px 10px; font-weight:600; }
QPushButton:hover { background:#232c3c; border-color:#3b4860; color:#ffffff; }
QPushButton:pressed { background:#1a2130; }
QPushButton:focus { border-color:#5b8cff; }
QPushButton:disabled { color:#5b6478; background:#171c24; border-color:#222a35; }

QPushButton#primary { border:1px solid #6d97ff; color:#ffffff;
                      background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                      stop:0 #6c99ff, stop:1 #4a78ef); }
QPushButton#primary:hover { border-color:#8db0ff;
                            background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                            stop:0 #7fa8ff, stop:1 #5b88f8); }
QPushButton#primary:pressed { background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                            stop:0 #4f7be6, stop:1 #3f6bd6); }
QPushButton#primary:disabled { background:#2b3549; border-color:#2b3549; color:#8b98ad; }

QPushButton#ghost { background:rgba(29, 36, 49, 0.6); border:1px solid #303c4f; color:#c9d4e8; }
QPushButton#ghost:hover { background:#222b3a; border-color:#42516b; }
QPushButton#ghost:pressed { background:#1b2331; }

QPushButton#mini { padding:1px 7px; font-size:10.5px; border-radius:6px; font-weight:400;
                   background:#1c2431; border:1px solid #2c3747; }
QPushButton#mini:hover { background:#253043; border-color:#3f4d66; }

/* 输入类：内嵌式描边，获得焦点时描边变蓝 */
QLineEdit, QComboBox { background:#161c25; color:#e2e9f7; border:1px solid #2a3444;
                       border-radius:7px; padding:4px 8px;
                       selection-background-color:#31446b; selection-color:#ffffff; }
QLineEdit:hover, QComboBox:hover { border-color:#37445a; }
QLineEdit:focus, QComboBox:focus { border-color:#5b8cff; background:#1a2130; }
QLineEdit { placeholder-text-color:#6f7b91; }
QComboBox::drop-down { border:none; width:18px; }
QComboBox::down-arrow { width:0; height:0; }
QComboBox QAbstractItemView { background:#1b2230; border:1px solid #2e394b; border-radius:8px;
                              padding:4px; outline:none;
                              selection-background-color:#263a5f; selection-color:#ffffff; }

/* 表格：表头压暗、行悬停提亮、选中用低饱和蓝，不抢图标本身 */
QTableWidget { background:#171c25; border:1px solid #232c3a; border-radius:10px;
               gridline-color:transparent; outline:none;
               selection-background-color:#243a5f; selection-color:#ffffff; }
QTableWidget::item { padding:1px 6px; border:none; }
QTableWidget::item:hover { background:#1d2530; }
QTableWidget::item:selected { background:#243a5f; color:#ffffff; }
QHeaderView::section { background:#141922; color:#8a96ad; padding:4px 6px 4px 0px;
                       border:none; border-bottom:1px solid #27303d; font-weight:600; font-size:11px; }
QTableCornerButton::section { background:#141922; border:none; }

/* 日志：比卡片更暗一档，让它像是"控制台" */
QPlainTextEdit { background:#10141b; border:1px solid #202836; border-radius:10px;
                 color:#8899b3; font-family:Consolas; font-size:10.5px; padding:4px 8px;
                 selection-background-color:#2b3f61; }
QProgressBar { background:#1a212b; border:none; border-radius:3px; text-align:center;
               color:transparent; max-height:6px; }
QProgressBar::chunk { border-radius:3px;
                      background:qlineargradient(x1:0, y1:0, x2:1, y2:0,
                      stop:0 #4d7bf0, stop:1 #79a1ff); }

QSlider::groove:horizontal { height:4px; background:#232c39; border-radius:2px; }
QSlider::sub-page:horizontal { background:#4d7bf0; border-radius:2px; }
QSlider::handle:horizontal { width:14px; margin:-5px 0; background:#8bb0ff; border-radius:7px; }
QSlider::handle:horizontal:hover { background:#a6c4ff; }
QSlider::groove:horizontal:disabled { background:#1d2430; }
QSlider::handle:horizontal:disabled { background:#39445a; }

QRadioButton { background:transparent; padding:2px 0; spacing:8px; }
QRadioButton::indicator { width:16px; height:16px; border-radius:8px;
                          border:1px solid #3c4860; background:#161c25; }
QRadioButton::indicator:hover { border-color:#5b6c8c; }
QRadioButton::indicator:checked { border:1px solid #7ba2ff;
                                  background:qradialgradient(cx:0.5, cy:0.5, radius:0.5,
                                  stop:0 #7ba2ff, stop:1 #4f7dfa); }
QRadioButton:disabled { color:#5b6478; }
QRadioButton::indicator:disabled { border-color:#2c3543; }

QCheckBox { background:transparent; padding:4px 0; spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border-radius:5px;
                       border:1px solid #3c4860; background:#161c25; }
QCheckBox::indicator:hover { border-color:#5b6c8c; }
QCheckBox::indicator:checked { border:1px solid #7ba2ff;
                               background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                               stop:0 #7ba2ff, stop:1 #4a78ef); }
QCheckBox:disabled { color:#5b6478; }

QScrollArea { background:transparent; border:none; }
QScrollArea > QWidget > QWidget { background:transparent; }
QScrollBar:vertical { background:transparent; width:9px; margin:2px; }
QScrollBar::handle:vertical { background:#2f394b; border-radius:4px; min-height:36px; }
QScrollBar::handle:vertical:hover { background:#3f4c64; }
QScrollBar::add-line, QScrollBar::sub-line { height:0; }
QScrollBar:horizontal { background:transparent; height:9px; margin:2px; }
QScrollBar::handle:horizontal { background:#2f394b; border-radius:4px; min-width:36px; }
QScrollBar::handle:horizontal:hover { background:#3f4c64; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; }

QListWidget { background:#171c25; border:1px solid #232c3a; border-radius:10px;
              padding:4px; outline:none; }
QListWidget::item { padding:6px 9px; border-radius:6px; color:#c6d0e2; }
QListWidget::item:hover { background:#1d2530; }
QListWidget::item:selected { background:#243a5f; color:#ffffff; }

/* 图标墙：一格一个程序，点一格右边出预览 */
QListWidget#icongrid { background:#151a23; border:1px solid #232c3a; border-radius:10px;
                       padding:6px; outline:none; }
QListWidget#icongrid::item { padding:5px 2px; border-radius:8px; color:#c6d0e2;
                             border:1px solid transparent; }
QListWidget#icongrid::item:hover { background:#1d2530; border-color:#2b3547; color:#ffffff; }
QListWidget#icongrid::item:selected { background:#22314c; border-color:#4d7bf0; color:#ffffff; }

QFrame#tileslot { background:#1a212b; border:1px solid #262f3e; border-radius:9px; }
QFrame#tilebtn { background:#1a212b; border:1px solid #262f3e; border-radius:9px; }
QFrame#tilebtn:hover { background:#212a38; border-color:#5b8cff; }
QLabel#tilecap { color:#8b96ad; font-size:11px; }

QFrame#upload { background:#151a24; border:1px dashed #3a4862; border-radius:10px; }
QFrame#upload:hover { background:#1a2233; border-color:#6f97ff; }

QMenu { background:#1a212d; border:1px solid #2e394b; border-radius:10px; padding:5px; }
QMenu::item { padding:5px 18px 5px 11px; border-radius:6px; color:#d9e2f4; }
QMenu::item:selected { background:#253753; color:#ffffff; }
QMenu::separator { height:1px; background:#2a3444; margin:5px 8px; }

QMessageBox { background:#141922; }
QMessageBox QLabel { color:#e2e9f7; }
QTextEdit, QTextBrowser { background:#12161e; border:1px solid #232b39; border-radius:10px;
                          color:#aab6cc; }
QToolTip { background:#1d2532; color:#e3eaf8; border:1px solid #38455d;
           border-radius:7px; padding:6px 9px; }
"""
