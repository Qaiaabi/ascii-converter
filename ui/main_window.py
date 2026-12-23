import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

import cv2
from PySide6.QtCore import Qt, QUrl, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from backends import create_wallpaper_backend
from services.paths import INPUT_DIR, OUTPUT_DIR, CONFIG_DIR, SETTINGS_FILE, ensure_data_dirs
from backends.base import BackendUnavailableError

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QBoxLayout,
    QFrame, QFileDialog, QSlider, QComboBox, QProgressBar, QMessageBox,
    QSizePolicy, QStackedWidget, QListWidget, QListWidgetItem, QTableWidget,
    QTableWidgetItem, QHeaderView, QScrollArea, QSpinBox, QColorDialog,
    QGroupBox, QFormLayout, QAbstractItemView, QLineEdit
)

ROOT = Path(__file__).resolve().parent.parent
APP_VERSION = "1.0.0-alpha.3"
THEMES = {"Blue": "blue.qss", "Hu Tao Red": "hutao.qss", "Cyber Purple": "purple.qss"}


def load_settings():
    defaults = {"density": 120, "fps": 24, "charset": "Standard", "theme": "Blue", "custom_accent": "#789cff"}
    try:
        data = json.loads(SETTINGS_FILE.read_text())
        defaults.update(data)
    except (OSError, json.JSONDecodeError):
        pass
    return defaults


def save_settings(settings):
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS_FILE.with_suffix(SETTINGS_FILE.suffix + ".tmp")
    temporary.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    temporary.replace(SETTINGS_FILE)


def video_metadata(path):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"duration": 0.0, "fps": 0.0, "width": 0, "height": 0}
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return {"duration": frames / fps if fps > 0 else 0.0, "fps": fps, "width": width, "height": height}


def fmt_duration(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"


class ConversionWorker(QThread):
    progress = Signal(int)
    completed = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, source, destination, density, fps, charset):
        super().__init__()
        self.source, self.destination = source, destination
        self.density, self.fps, self.charset = density, fps, charset
        import threading
        self.cancel_event = threading.Event()

    def request_cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            from core.converter import convert_video, ConversionCancelledError
            result = convert_video(
                input_path=self.source, output_path=self.destination,
                columns=self.density, fps=self.fps, charset_name=self.charset,
                progress_callback=self.progress.emit,
                cancel_event=self.cancel_event,
            )
            self.completed.emit(str(result))
        except ConversionCancelledError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class YouTubeDownloadWorker(QThread):
    progress = Signal(int)
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, url, temp_dir):
        super().__init__()
        self.url = url
        self.temp_dir = Path(temp_dir)

    def run(self):
        try:
            import yt_dlp

            self.temp_dir.mkdir(parents=True, exist_ok=True)
            def hook(data):
                if data.get("status") == "downloading":
                    total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
                    downloaded = data.get("downloaded_bytes", 0)
                    if total:
                        self.progress.emit(max(0, min(100, int(downloaded * 100 / total))))
                elif data.get("status") == "finished":
                    self.progress.emit(100)

            options = {
                "format": "bestvideo*+bestaudio/best",
                "outtmpl": str(self.temp_dir / "%(title).100B [%(id)s].%(ext)s"),
                "merge_output_format": "mp4",
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [hook],
            }
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(self.url, download=True)
                filename = Path(ydl.prepare_filename(info))
                # yt-dlp may merge the downloaded streams into MP4.
                merged = filename.with_suffix(".mp4")
                if merged.exists():
                    filename = merged
                if not filename.exists():
                    candidates = sorted(self.temp_dir.glob(f"*[{info.get('id', '')}]*"))
                    if not candidates:
                        candidates = list(self.temp_dir.iterdir())
                    if not candidates:
                        raise FileNotFoundError("Downloaded video was not found.")
                    filename = candidates[0]
            self.completed.emit(str(filename))
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_data_dirs()
        self.settings = load_settings()
        self.worker = None
        self.wallpaper_backend = create_wallpaper_backend()
        self.selected_video = None
        self.source_video = None
        self.temporary_download = False
        self.download_worker = None
        self._close_when_workers_done = False
        self._exit_after_cancel = False
        self.library = []
        self.setWindowTitle(f"ASCII Converter · v{APP_VERSION}")
        self.setWindowIcon(QIcon(str(ROOT / "assets" / "logo.svg")))
        self.resize(1280, 850)
        self.setMinimumSize(640, 480)
        self.build_ui()
        self.apply_theme()
        self.refresh_library()
        self.sync_settings_to_converter()
        self.apply_responsive_layout()

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Compact fixed navigation rail
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(218)
        self.sidebar = sidebar
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 26, 18, 22)
        side.setSpacing(11)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(11)
        logo_mark = QLabel()
        logo_mark.setObjectName("logoMark")
        logo_mark.setFixedSize(46, 46)
        logo_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_icon = QIcon(str(ROOT / "assets" / "logo.svg"))
        logo_mark.setPixmap(logo_icon.pixmap(42, 42))
        brand_row.addWidget(logo_mark, 0, Qt.AlignmentFlag.AlignVCenter)
        brand = QLabel("ASCII\nCONVERTER")
        brand.setObjectName("brand")
        brand_row.addWidget(brand, 1, Qt.AlignmentFlag.AlignVCenter)
        side.addLayout(brand_row)
        self.brand_label = brand
        tagline = QLabel("LIVE WALLPAPER\nCREATION STUDIO")
        tagline.setObjectName("muted")
        tagline.setWordWrap(True)
        side.addWidget(tagline)
        self.tagline_label = tagline
        side.addSpacing(28)
        nav_caption = QLabel("WORKSPACE")
        nav_caption.setObjectName("navCaption")
        side.addWidget(nav_caption)
        self.nav_caption = nav_caption
        self.nav_buttons = []
        self.nav_button_labels = []
        for index, (label, symbol) in enumerate([
            ("Dashboard", "⌂"), ("Converter", "▧"), ("Wallpaper", "▣"), ("Settings", "⚙")
        ]):
            button = QPushButton(f"{symbol}   {label}")
            button.setObjectName("navButton")
            button.setMinimumHeight(44)
            button.setProperty("active", index == 0)
            button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            side.addWidget(button)
            self.nav_buttons.append(button)
            self.nav_button_labels.append(f"{symbol}   {label}")
        side.addStretch(1)
        status_card = QFrame()
        status_card.setObjectName("statusCard")
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(12, 11, 12, 11)
        status_layout.setSpacing(5)
        status_label = QLabel("SYSTEM STATUS")
        status_label.setObjectName("navCaption")
        status_layout.addWidget(status_label)
        self.engine_status = QLabel("●  ENGINE READY")
        self.engine_status.setObjectName("status")
        self.engine_status.setWordWrap(True)
        status_layout.addWidget(self.engine_status)
        side.addWidget(status_card)
        self.status_card = status_card
        version = QLabel(f"ASCII CONVERTER  ·  v{APP_VERSION}")
        version.setObjectName("muted")
        side.addWidget(version)
        self.version_label = version
        self.sidebar_layout = side
        outer.addWidget(sidebar)

        main = QWidget()
        main.setObjectName("mainContent")
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(17)
        self.main_layout = main_layout

        header = QHBoxLayout()
        heading_box = QVBoxLayout()
        heading_box.setSpacing(4)
        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("pageTitle")
        self.page_subtitle = QLabel("Your personal ASCII wallpaper workspace.")
        self.page_subtitle.setObjectName("muted")
        self.page_subtitle.setWordWrap(True)
        heading_box.addWidget(self.page_title)
        heading_box.addWidget(self.page_subtitle)
        header.addLayout(heading_box)
        header.addStretch(1)
        self.header_library_count = QLabel("0 WALLPAPERS")
        self.header_library_count.setObjectName("headerPill")
        header.addWidget(self.header_library_count, 0, Qt.AlignmentFlag.AlignVCenter)

        window_controls = QHBoxLayout()
        window_controls.setSpacing(6)
        minimize_button = QPushButton("—")
        minimize_button.setObjectName("windowControl")
        minimize_button.setToolTip("Minimize")
        minimize_button.setFixedSize(34, 34)
        minimize_button.clicked.connect(self.showMinimized)
        maximize_button = QPushButton("□")
        maximize_button.setObjectName("windowControl")
        maximize_button.setToolTip("Maximize / Restore")
        maximize_button.setFixedSize(34, 34)
        maximize_button.clicked.connect(self.toggle_maximized)
        close_button = QPushButton("×")
        close_button.setObjectName("closeButton")
        close_button.setToolTip("Close ASCII Converter")
        close_button.setFixedSize(38, 34)
        close_button.clicked.connect(self.close)
        window_controls.addWidget(minimize_button)
        window_controls.addWidget(maximize_button)
        window_controls.addWidget(close_button)
        header.addLayout(window_controls)
        main_layout.addLayout(header)
        self.header_layout = header
        self.heading_box = heading_box

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        main_layout.addWidget(self.pages, 1)
        outer.addWidget(main, 1)

        self.dashboard_page = self.make_dashboard_page()
        self.converter_page = self.make_converter_page()
        self.wallpaper_page = self.make_wallpaper_page()
        self.settings_page = self.make_settings_page()
        self.pages.addWidget(self.wrap_page(self.dashboard_page))
        self.pages.addWidget(self.wrap_page(self.converter_page))
        self.pages.addWidget(self.wrap_page(self.wallpaper_page))
        self.pages.addWidget(self.wrap_page(self.settings_page))

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.preview_widget)

    def card(self, title):
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        return frame, layout

    def make_dashboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # Intro banner / quick action strip
        banner = QFrame()
        banner.setObjectName("heroCard")
        banner_layout = QHBoxLayout(banner)
        banner_layout.setContentsMargins(20, 17, 20, 17)
        self.dashboard_banner_layout = banner_layout
        welcome_box = QVBoxLayout()
        welcome_box.setSpacing(5)
        welcome = QLabel("Welcome to your ASCII workspace")
        welcome.setObjectName("heroTitle")
        welcome_sub = QLabel("Convert videos, curate your library, and bring your desktop to life.")
        welcome_sub.setObjectName("muted")
        welcome_sub.setWordWrap(True)
        welcome_box.addWidget(welcome)
        welcome_box.addWidget(welcome_sub)
        banner_layout.addLayout(welcome_box, 1)
        quick_convert = QPushButton("＋  NEW CONVERSION")
        quick_convert.setObjectName("primaryButton")
        quick_convert.clicked.connect(lambda: self.navigate(1))
        banner_layout.addWidget(quick_convert, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(banner)

        body = QHBoxLayout()
        body.setSpacing(14)
        self.dashboard_body_layout = body
        library_card, library_layout = self.card("YOUR LIBRARY")
        library_toolbar = QHBoxLayout()
        self.dashboard_count = QLabel("0 converted videos")
        self.dashboard_count.setObjectName("muted")
        library_toolbar.addWidget(self.dashboard_count)
        library_toolbar.addStretch(1)
        refresh = QPushButton("↻")
        refresh.setToolTip("Refresh library")
        refresh.clicked.connect(self.refresh_library)
        library_toolbar.addWidget(refresh)
        library_layout.addLayout(library_toolbar)
        self.dashboard_list = QListWidget()
        self.dashboard_list.setObjectName("libraryList")
        self.dashboard_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.dashboard_list.setMinimumWidth(0)
        self.dashboard_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.dashboard_list.currentItemChanged.connect(self.dashboard_selection_changed)
        self.dashboard_list.itemDoubleClicked.connect(lambda item: self.preview_selected())
        library_layout.addWidget(self.dashboard_list, 1)
        body.addWidget(library_card, 5)

        preview_card, preview_layout = self.card("PREVIEW & CONTROLS")
        self.preview_widget = QVideoWidget()
        self.preview_widget.setObjectName("videoPreview")
        self.preview_widget.setMinimumHeight(150)
        self.preview_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_widget.hide()
        preview_layout.addWidget(self.preview_widget, 1)
        self.preview_info = QLabel("Select a converted video to see its details.")
        self.preview_info.setObjectName("muted")
        self.preview_info.setWordWrap(True)
        preview_layout.addWidget(self.preview_info)
        self.dashboard_apply = QPushButton("▣  SET AS WALLPAPER")
        self.dashboard_apply.setObjectName("primaryButton")
        self.dashboard_apply.clicked.connect(self.apply_selected_wallpaper)
        self.dashboard_stop = QPushButton("■  STOP WALLPAPER")
        self.dashboard_stop.clicked.connect(self.stop_wallpaper)
        preview_layout.addWidget(self.dashboard_apply)
        preview_layout.addWidget(self.dashboard_stop)
        body.addWidget(preview_card, 4)
        layout.addLayout(body, 1)

        hint = QLabel("TIP  ·  Use ↑ / ↓ to browse your videos. Double-click an item to preview it.")
        hint.setObjectName("muted")
        layout.addWidget(hint)
        return page

    def make_converter_page(self):
        """Responsive converter workspace: source preview above, controls below."""
        page = QWidget()
        page.setObjectName("converterPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        # SOURCE / PREVIEW -------------------------------------------------
        source_card, source_layout = self.card("SOURCE VIDEO")
        source_toolbar = QHBoxLayout()
        source_toolbar.setSpacing(10)
        self.source_toolbar_layout = source_toolbar

        source_info = QVBoxLayout()
        source_info.setSpacing(3)
        source_heading = QLabel("Choose a video to transform")
        source_heading.setObjectName("converterLead")
        self.source_label = QLabel("No source video selected · MP4, MKV, MOV, AVI, WEBM")
        self.source_label.setObjectName("muted")
        self.source_label.setWordWrap(True)
        source_info.addWidget(source_heading)
        source_info.addWidget(self.source_label)
        source_toolbar.addLayout(source_info, 1)

        browse = QPushButton("＋  IMPORT VIDEO")
        browse.setObjectName("primaryButton")
        browse.setMinimumHeight(40)
        browse.clicked.connect(self.import_video)
        source_toolbar.addWidget(browse, 0, Qt.AlignmentFlag.AlignVCenter)
        source_layout.addLayout(source_toolbar)

        youtube_row = QHBoxLayout()
        youtube_row.setSpacing(8)
        self.youtube_row_layout = youtube_row
        self.youtube_url = QLineEdit()
        self.youtube_url.setPlaceholderText("Paste a YouTube URL (videos you own or are authorized to use)")
        self.youtube_url.setMinimumHeight(38)
        youtube_row.addWidget(self.youtube_url, 1)
        self.youtube_button = QPushButton("↓  DOWNLOAD & CONVERT")
        self.youtube_button.setObjectName("secondaryButton")
        self.youtube_button.setMinimumHeight(38)
        self.youtube_button.clicked.connect(self.download_youtube_video)
        youtube_row.addWidget(self.youtube_button)
        source_layout.addLayout(youtube_row)
        youtube_note = QLabel("Downloads one video for which you have permission. The temporary source is deleted after conversion.")
        youtube_note.setObjectName("muted")
        youtube_note.setWordWrap(True)
        source_layout.addWidget(youtube_note)

        self.source_preview = QVideoWidget()
        self.source_preview.setObjectName("videoPreview")
        self.source_preview.setMinimumHeight(150)
        self.source_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.source_preview.hide()
        source_layout.addWidget(self.source_preview, 1)
        outer.addWidget(source_card, 5)

        # CONFIGURATION + RENDER -----------------------------------------
        lower = QHBoxLayout()
        lower.setSpacing(14)
        self.converter_lower_layout = lower

        config_card, config_layout = self.card("ASCII CONFIGURATION")
        config_intro = QLabel("Fine-tune the output before rendering.")
        config_intro.setObjectName("muted")
        config_intro.setWordWrap(True)
        config_layout.addWidget(config_intro)

        form = QFormLayout()
        form.setContentsMargins(0, 5, 0, 0)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(13)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

        self.density_slider = QSlider(Qt.Orientation.Horizontal)
        self.density_slider.setRange(40, 500)
        self.density_slider.setSingleStep(10)
        self.density_slider.valueChanged.connect(
            lambda value: self.density_value.setText(str(value))
        )
        density_row = QHBoxLayout()
        density_row.setSpacing(10)
        density_row.addWidget(self.density_slider, 1)
        self.density_value = QLabel("120")
        self.density_value.setObjectName("valueLabel")
        self.density_value.setMinimumWidth(38)
        self.density_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        density_row.addWidget(self.density_value)
        form.addRow("Character Density", density_row)

        self.fps_combo = QComboBox()
        self.fps_combo.addItems(["15", "24", "30", "60"])
        self.fps_combo.setMinimumHeight(38)
        form.addRow("Output FPS", self.fps_combo)

        self.charset_combo = QComboBox()
        self.charset_combo.addItems(["Standard", "Dense", "Minimal", "Binary", "Blocks"])
        self.charset_combo.setMinimumHeight(38)
        form.addRow("Character Set", self.charset_combo)
        config_layout.addLayout(form)
        lower.addWidget(config_card, 6)

        render_card, render_layout = self.card("RENDER QUEUE")
        render_desc = QLabel(
            "Your ASCII video will be saved in the output folder using the source filename."
        )
        render_desc.setObjectName("muted")
        render_desc.setWordWrap(True)
        render_layout.addWidget(render_desc)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("READY  ·  %p%")
        self.progress.setMinimumHeight(22)
        render_layout.addWidget(self.progress)

        self.convert_button = QPushButton("◈  CONVERT TO ASCII")
        self.convert_button.setObjectName("primaryButton")
        self.convert_button.setMinimumHeight(42)
        self.convert_button.clicked.connect(self.start_conversion)
        self.convert_button.setEnabled(False)
        render_layout.addWidget(self.convert_button)

        self.cancel_convert_button = QPushButton("■  CANCEL CONVERSION")
        self.cancel_convert_button.setObjectName("secondaryButton")
        self.cancel_convert_button.setMinimumHeight(38)
        self.cancel_convert_button.setEnabled(False)
        self.cancel_convert_button.clicked.connect(self.cancel_conversion)
        render_layout.addWidget(self.cancel_convert_button)

        render_hint = QLabel("Tip: higher density creates more character detail and may take longer to render.")
        render_hint.setObjectName("muted")
        render_hint.setWordWrap(True)
        render_layout.addWidget(render_hint)
        render_layout.addStretch(1)
        lower.addWidget(render_card, 4)

        outer.addLayout(lower, 3)
        return page

    def make_wallpaper_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        card, card_layout = self.card("WALLPAPER LIBRARY")
        controls = QHBoxLayout()
        self.wallpaper_controls_layout = controls
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Date Created · Newest", "Date Created · Oldest", "Duration · Longest", "Duration · Shortest", "FPS · Highest", "FPS · Lowest"])
        self.sort_combo.currentIndexChanged.connect(self.refresh_library)
        controls.addWidget(QLabel("Sort by"))
        controls.addWidget(self.sort_combo)
        controls.addStretch()
        refresh = QPushButton("↻ Refresh")
        refresh.clicked.connect(self.refresh_library)
        controls.addWidget(refresh)
        card_layout.addLayout(controls)
        self.wallpaper_table = QTableWidget(0, 4)
        self.wallpaper_table.setHorizontalHeaderLabels(["Filename", "Duration", "FPS", "Date Created"])
        self.wallpaper_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 4):
            self.wallpaper_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.wallpaper_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.wallpaper_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.wallpaper_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.wallpaper_table.itemSelectionChanged.connect(self.table_selection_changed)
        self.wallpaper_table.doubleClicked.connect(lambda index: self.apply_selected_wallpaper())
        card_layout.addWidget(self.wallpaper_table, 1)
        buttons = QHBoxLayout()
        self.wallpaper_actions_layout = buttons
        preview = QPushButton("Preview")
        preview.clicked.connect(self.preview_selected)
        set_wall = QPushButton("Set as Wallpaper")
        set_wall.setObjectName("primaryButton")
        set_wall.clicked.connect(self.apply_selected_wallpaper)
        stop = QPushButton("Stop Wallpaper")
        stop.clicked.connect(self.stop_wallpaper)
        buttons.addWidget(preview)
        buttons.addWidget(set_wall)
        buttons.addWidget(stop)
        card_layout.addLayout(buttons)
        layout.addWidget(card, 1)
        return page

    def make_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        defaults, defaults_layout = self.card("DEFAULT CONVERSION SETTINGS")
        form = QFormLayout()
        self.default_density = QSpinBox()
        self.default_density.setRange(40, 500)
        self.default_fps = QComboBox()
        self.default_fps.addItems(["15", "24", "30", "60"])
        self.default_charset = QComboBox()
        self.default_charset.addItems(["Standard", "Dense", "Minimal", "Binary", "Blocks"])
        form.addRow("Character Density", self.default_density)
        form.addRow("Output FPS", self.default_fps)
        form.addRow("Character Set", self.default_charset)
        defaults_layout.addLayout(form)
        theme_card, theme_layout = self.card("APPEARANCE")
        theme_form = QFormLayout()
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Blue", "Hu Tao Red", "Cyber Purple", "Custom Accent"])
        self.theme_combo.currentTextChanged.connect(self.theme_choice_changed)
        theme_form.addRow("Color Palette", self.theme_combo)
        theme_layout.addLayout(theme_form)
        theme_buttons = QHBoxLayout()
        self.settings_theme_buttons_layout = theme_buttons
        self.color_button = QPushButton("Choose Custom Accent")
        self.color_button.clicked.connect(self.choose_accent)
        self.auto_theme_button = QPushButton("◉  Sample Desktop Theme")
        self.auto_theme_button.clicked.connect(self.sample_desktop_theme)
        theme_buttons.addWidget(self.color_button)
        theme_buttons.addWidget(self.auto_theme_button)
        theme_layout.addLayout(theme_buttons)
        note = QLabel("Adaptive mode captures the desktop only after you press the button and approve the screenshot.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        theme_layout.addWidget(note)
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)
        self.settings_cards_layout = cards_row
        cards_row.addWidget(defaults, 1)
        cards_row.addWidget(theme_card, 1)
        layout.addLayout(cards_row)

        actions = QHBoxLayout()
        self.settings_actions_layout = actions
        save = QPushButton("Save Settings")
        save.setObjectName("primaryButton")
        save.clicked.connect(self.save_preferences)
        reset = QPushButton("Reset to Default")
        reset.clicked.connect(self.reset_preferences)
        actions.addWidget(save)
        actions.addWidget(reset)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        return page

    def wrap_page(self, page):
        """Give each workspace page its own scroll viewport on compact screens."""
        scroll = QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        page.setMinimumWidth(0)
        page.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        scroll.setWidget(page)
        return scroll

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_responsive_layout()

    def apply_responsive_layout(self):
        """Reflow cards and navigation according to the actual window width."""
        if not hasattr(self, "main_layout"):
            return
        width = self.width()
        compact = width < 1080
        narrow = width < 820
        very_narrow = width < 700

        self.sidebar.setFixedWidth(72 if narrow else 196 if compact else 218)
        self.sidebar_layout.setContentsMargins(9 if narrow else 15, 20, 9 if narrow else 15, 16)
        self.brand_label.setVisible(not narrow)
        self.tagline_label.setVisible(not narrow)
        self.nav_caption.setVisible(not narrow)
        self.status_card.setVisible(not narrow)
        self.version_label.setVisible(not narrow)
        for button, label in zip(self.nav_buttons, self.nav_button_labels):
            button.setText(label.split("   ")[0] if narrow else label)
            button.setToolTip(label.split("   ", 1)[-1] if narrow else "")
            button.setMinimumHeight(42 if narrow else 44)
            button.setStyleSheet("text-align:center; padding:10px 4px;" if narrow else "")

        horizontal_margin = 14 if compact else 28
        vertical_margin = 14 if compact else 24
        self.main_layout.setContentsMargins(horizontal_margin, vertical_margin,
                                             horizontal_margin, vertical_margin)
        self.main_layout.setSpacing(12 if compact else 17)
        self.header_library_count.setVisible(not very_narrow)
        self.header_layout.setSpacing(8 if compact else 14)
        self.page_title.setProperty("compact", compact)

        direction = (QBoxLayout.Direction.TopToBottom if compact
                     else QBoxLayout.Direction.LeftToRight)
        self.dashboard_body_layout.setDirection(direction)
        self.converter_lower_layout.setDirection(direction)
        self.settings_cards_layout.setDirection(direction)
        self.dashboard_banner_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.wallpaper_controls_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.wallpaper_actions_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.settings_theme_buttons_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.settings_actions_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.source_toolbar_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.youtube_row_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.youtube_button.setSizePolicy(
            QSizePolicy.Policy.Expanding if narrow else QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed
        )
        self.source_preview.setMinimumHeight(130 if compact else 190)
        self.preview_widget.setMinimumHeight(130 if compact else 180)

        # Allow forms and tables to shrink instead of forcing the window wider.
        self.dashboard_list.setMinimumWidth(0)
        self.wallpaper_table.setMinimumWidth(0)
        self.youtube_url.setMinimumWidth(0)
        self.youtube_button.setMinimumWidth(0)
        self.convert_button.setMinimumWidth(0)
        self.density_slider.setMinimumWidth(0)

    def toggle_maximized(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        # QVideoWidget can use a native video surface on Linux. Explicitly hide
        # inactive surfaces so they cannot paint over another stacked page.
        self.preview_widget.setVisible(index == 0 and self.player.source().isValid())
        self.source_preview.setVisible(index == 1 and bool(self.source_video and self.source_video.exists()))
        titles = [
            ("Dashboard", "Manage your converted videos and live wallpaper."),
            ("Converter", "Transform a video into a colorful ASCII animation."),
            ("Wallpaper", "Browse, sort, preview, and apply your wallpaper library."),
            ("Settings", "Customize default conversion options and application colors.")
        ]
        self.page_title.setText(titles[index][0])
        self.page_subtitle.setText(titles[index][1])
        for i, button in enumerate(self.nav_buttons):
            button.setProperty("active", i == index)
            button.style().unpolish(button)
            button.style().polish(button)
        if index in (0, 2):
            self.refresh_library()

    def apply_theme(self):
        theme = self.settings.get("theme", "Blue")
        filename = THEMES.get(theme, "blue.qss")
        qss = (ROOT / "ui" / "styles" / filename).read_text()
        if theme == "Custom Accent":
            accent = self.settings.get("custom_accent", "#789cff")
            qss = qss.replace("#527fd2", accent).replace("#78a5ff", accent)
        self.setStyleSheet(qss)

    def sync_settings_to_converter(self):
        self.density_slider.setValue(int(self.settings.get("density", 120)))
        self.fps_combo.setCurrentText(str(self.settings.get("fps", 24)))
        self.charset_combo.setCurrentText(self.settings.get("charset", "Standard"))
        self.default_density.setValue(int(self.settings.get("density", 120)))
        self.default_fps.setCurrentText(str(self.settings.get("fps", 24)))
        self.default_charset.setCurrentText(self.settings.get("charset", "Standard"))
        self.theme_combo.setCurrentText(self.settings.get("theme", "Blue"))

    def import_video(self):
        INPUT_DIR.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getOpenFileName(self, "Choose source video", str(INPUT_DIR),
                                               "Video Files (*.mp4 *.mkv *.mov *.avi *.webm)")
        if not path:
            return
        self.source_video = Path(path)
        self.temporary_download = False
        self.source_label.setText(str(self.source_video))
        self.convert_button.setEnabled(True)
        self.source_player = getattr(self, "source_player", QMediaPlayer(self))
        self.source_audio = getattr(self, "source_audio", QAudioOutput(self))
        self.source_audio.setVolume(0)
        self.source_player.setAudioOutput(self.source_audio)
        self.source_player.setVideoOutput(self.source_preview)
        self.source_preview.show()
        self.source_player.setSource(QUrl.fromLocalFile(path))
        self.source_player.play()

    def download_youtube_video(self):
        url = self.youtube_url.text().strip()
        if not url:
            QMessageBox.warning(self, "YouTube URL missing", "Paste a YouTube video URL first.")
            return
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "Conversion busy", "Wait for the current conversion to finish.")
            return
        if self.download_worker and self.download_worker.isRunning():
            return
        temp_dir = INPUT_DIR / ".youtube_temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        self.youtube_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setFormat("DOWNLOADING VIDEO · %p%")
        self.engine_status.setText("●  DOWNLOADING")
        self.download_worker = YouTubeDownloadWorker(url, temp_dir)
        self.download_worker.progress.connect(self.progress.setValue)
        self.download_worker.completed.connect(self.youtube_download_finished)
        self.download_worker.failed.connect(self.youtube_download_failed)
        self.download_worker.start()

    def youtube_download_finished(self, path):
        self.source_video = Path(path)
        self.temporary_download = True
        self.source_label.setText(f"Downloaded: {self.source_video.name}")
        self.youtube_button.setEnabled(True)
        self.progress.setValue(0)
        self.progress.setFormat("DOWNLOAD COMPLETE · STARTING CONVERSION")
        self.start_conversion()

    def youtube_download_failed(self, error):
        self.youtube_button.setEnabled(True)
        temp_dir = INPUT_DIR / ".youtube_temp"
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        self.convert_button.setEnabled(bool(self.source_video and self.source_video.exists()))
        self.progress.setFormat("DOWNLOAD FAILED")
        self.engine_status.setText("●  ENGINE READY")
        QMessageBox.critical(self, "YouTube download failed", str(error))

    def cleanup_temporary_download(self):
        if not self.temporary_download or not self.source_video:
            return
        try:
            self.source_video.unlink(missing_ok=True)
            temp_dir = INPUT_DIR / ".youtube_temp"
            if temp_dir.exists() and not any(temp_dir.iterdir()):
                temp_dir.rmdir()
        except OSError as exc:
            QMessageBox.warning(self, "Temporary file cleanup", f"Could not delete downloaded source:\n{exc}")
        self.source_video = None
        self.temporary_download = False
        self.source_label.setText("Temporary YouTube source removed after conversion.")
        self.convert_button.setEnabled(False)

    def unique_output_path(self, source):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        candidate = OUTPUT_DIR / f"{source.stem}.mp4"
        suffix = 2
        # Never overwrite an existing output or the source itself.
        while candidate.exists():
            candidate = OUTPUT_DIR / f"{source.stem}_{suffix}.mp4"
            suffix += 1
        return candidate

    def start_conversion(self):
        if not self.source_video or not self.source_video.exists():
            QMessageBox.warning(self, "Source missing", "Please import a valid video first.")
            return
        if self.worker and self.worker.isRunning():
            return
        destination = self.unique_output_path(self.source_video)
        density = self.density_slider.value()
        fps = int(self.fps_combo.currentText())
        charset = self.charset_combo.currentText()
        self.convert_button.setEnabled(False)
        self.cancel_convert_button.setEnabled(True)
        self.youtube_button.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setFormat("CONVERTING · %p%")
        self.engine_status.setText("●  CONVERTING")
        self.worker = ConversionWorker(str(self.source_video), str(destination), density, fps, charset)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.completed.connect(self.conversion_finished)
        self.worker.failed.connect(self.conversion_failed)
        self.worker.cancelled.connect(self.conversion_cancelled)
        self.worker.start()

    def cancel_conversion(self):
        if self.worker and self.worker.isRunning():
            self.cancel_convert_button.setEnabled(False)
            self.progress.setFormat("CANCELLING CONVERSION · %p%")
            self.engine_status.setText("●  CANCELLING")
            self.worker.request_cancel()

    def conversion_cancelled(self):
        self.convert_button.setEnabled(bool(self.source_video and self.source_video.exists()))
        self.cancel_convert_button.setEnabled(False)
        self.youtube_button.setEnabled(True)
        self.cleanup_temporary_download()
        self.progress.setFormat("CONVERSION CANCELLED")
        self.engine_status.setText("●  ENGINE READY")

    def conversion_finished(self, output_path):
        self.convert_button.setEnabled(True)
        self.cancel_convert_button.setEnabled(False)
        self.youtube_button.setEnabled(True)
        self.cleanup_temporary_download()
        self.progress.setValue(100)
        self.progress.setFormat("CONVERSION COMPLETE")
        self.engine_status.setText("●  ENGINE READY")
        self.settings.update({"density": self.density_slider.value(),
                              "fps": int(self.fps_combo.currentText()),
                              "charset": self.charset_combo.currentText()})
        save_settings(self.settings)
        self.refresh_library()
        self.navigate(0)
        QMessageBox.information(self, "Conversion complete", f"Created:\n{Path(output_path).name}")

    def conversion_failed(self, error):
        self.convert_button.setEnabled(True)
        self.cancel_convert_button.setEnabled(False)
        self.youtube_button.setEnabled(True)
        self.cleanup_temporary_download()
        self.progress.setFormat("CONVERSION FAILED")
        self.engine_status.setText("●  ENGINE ERROR")
        QMessageBox.critical(self, "Conversion error", error)

    def refresh_library(self, *_):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        records = []
        for path in OUTPUT_DIR.iterdir():
            if path.is_file() and path.suffix.lower() in {".mp4", ".mkv", ".mov", ".webm", ".avi"}:
                meta = video_metadata(path)
                stat = path.stat()
                records.append({"path": path, "name": path.name, **meta, "created": stat.st_mtime,
                                "date": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")})
        sort_index = self.sort_combo.currentIndex() if hasattr(self, "sort_combo") else 0
        sorters = [
            lambda x: x["created"], lambda x: -x["created"],
            lambda x: x["duration"], lambda x: -x["duration"],
            lambda x: x["fps"], lambda x: -x["fps"]
        ]
        records.sort(key=sorters[sort_index] if sort_index < len(sorters) else sorters[0], reverse=sort_index in (0, 2, 4))
        self.library = records
        if hasattr(self, "dashboard_list"):
            self.dashboard_list.blockSignals(True)
            self.dashboard_list.clear()
            for record in records:
                item = QListWidgetItem(f"▣  {record['name']}     ·     {fmt_duration(record['duration'])}     ·     {record['fps']:.0f} FPS     ·     {record['date']}")
                item.setData(Qt.ItemDataRole.UserRole, str(record["path"]))
                self.dashboard_list.addItem(item)
            self.dashboard_list.blockSignals(False)
            self.dashboard_count.setText(f"{len(records)} converted videos")
            self.header_library_count.setText(f"{len(records)} WALLPAPERS")
            if records:
                self.dashboard_list.setCurrentRow(0)
            else:
                self.preview_info.setText("Your output folder is empty. Convert a video to get started.")
        if not hasattr(self, "dashboard_list"):
            self.header_library_count.setText(f"{len(records)} WALLPAPERS")
        if hasattr(self, "wallpaper_table"):
            self.wallpaper_table.setSortingEnabled(False)
            self.wallpaper_table.setRowCount(len(records))
            for row, record in enumerate(records):
                values = [record["name"], fmt_duration(record["duration"]), f"{record['fps']:.2f}", record["date"]]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if col == 0:
                        item.setData(Qt.ItemDataRole.UserRole, str(record["path"]))
                    self.wallpaper_table.setItem(row, col, item)
            self.wallpaper_table.setSortingEnabled(True)

    def dashboard_selection_changed(self, current, previous):
        if not current:
            self.selected_video = None
            return
        self.selected_video = Path(current.data(Qt.ItemDataRole.UserRole))
        record = next((r for r in self.library if r["path"] == self.selected_video), None)
        if record:
            self.preview_info.setText(
                f"{record['name']}  ·  {fmt_duration(record['duration'])}  ·  {record['fps']:.2f} FPS  ·  {record['width']}×{record['height']}"
            )

    def table_selection_changed(self):
        row = self.wallpaper_table.currentRow()
        if row >= 0:
            item = self.wallpaper_table.item(row, 0)
            if item:
                self.selected_video = Path(item.data(Qt.ItemDataRole.UserRole))

    def preview_selected(self):
        path = self.current_selected_path()
        if not path or not path.exists():
            QMessageBox.information(self, "Select a video", "Select a video from the library first.")
            return
        self.preview_widget.show()
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()
        self.selected_video = path

    def current_selected_path(self):
        if self.pages.currentIndex() == 2 and self.wallpaper_table.currentRow() >= 0:
            item = self.wallpaper_table.item(self.wallpaper_table.currentRow(), 0)
            return Path(item.data(Qt.ItemDataRole.UserRole)) if item else None
        return self.selected_video

    def apply_selected_wallpaper(self):
        path = self.current_selected_path()
        if not path or not path.is_file():
            QMessageBox.information(self, "Select a video", "Choose a converted video first.")
            return
        self.stop_wallpaper(show_message=False)
        try:
            self.wallpaper_backend.start(path)
            self.engine_status.setText(f"●  WALLPAPER: {path.name}")
            QMessageBox.information(self, "Wallpaper applied", f"Now playing:\n{path.name}")
        except (BackendUnavailableError, FileNotFoundError) as exc:
            QMessageBox.warning(self, "Wallpaper unavailable", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Wallpaper error", str(exc))

    def stop_wallpaper(self, show_message=True):
        if not self.wallpaper_backend.is_running:
            if show_message:
                QMessageBox.information(self, "Wallpaper", "No wallpaper process is managed by this app.")
            return
        try:
            self.wallpaper_backend.stop()
        except Exception as exc:
            QMessageBox.warning(self, "Wallpaper stop failed", str(exc))
            return
        self.engine_status.setText("●  ENGINE READY")
        if show_message:
            QMessageBox.information(self, "Wallpaper stopped", "Wallpaper launched by ASCII Converter was stopped.")

    def theme_choice_changed(self, theme):
        if theme in THEMES:
            self.settings["theme"] = theme
            self.apply_theme()

    def choose_accent(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.settings["theme"] = "Custom Accent"
            self.settings["custom_accent"] = color.name()
            self.theme_combo.setCurrentText("Custom Accent")
            self.apply_theme()

    def sample_desktop_theme(self):
        answer = QMessageBox.question(
            self, "Desktop screenshot permission",
            "This will capture one screenshot of your current desktop using grim, sample its dominant color, and discard the screenshot. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        grim = shutil.which("grim")
        if not grim:
            QMessageBox.warning(self, "grim not found", "Install grim to enable desktop color sampling on Hyprland.")
            return
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        temp = CONFIG_DIR / ".desktop-theme-sample.png"
        try:
            subprocess.run([grim, str(temp)], check=True, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            image = cv2.imread(str(temp))
            if image is None:
                raise RuntimeError("Could not read the captured screenshot.")
            pixels = image.reshape(-1, 3)
            # Ignore very dark pixels and use a sampled median for a restrained accent.
            bright = pixels[pixels.mean(axis=1) > 65]
            if len(bright) == 0:
                bright = pixels
            b, g, r = [int(v) for v in bright.mean(axis=0)]
            accent = f"#{r:02x}{g:02x}{b:02x}"
            self.settings["theme"] = "Custom Accent"
            self.settings["custom_accent"] = accent
            self.theme_combo.setCurrentText("Custom Accent")
            self.apply_theme()
            QMessageBox.information(self, "Theme sampled", f"Desktop accent sampled: {accent}")
        except Exception as exc:
            QMessageBox.critical(self, "Theme sampling failed", str(exc))
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass

    def save_preferences(self):
        self.settings.update({
            "density": self.default_density.value(),
            "fps": int(self.default_fps.currentText()),
            "charset": self.default_charset.currentText(),
            "theme": self.theme_combo.currentText()
        })
        save_settings(self.settings)
        self.sync_settings_to_converter()
        self.apply_theme()
        QMessageBox.information(self, "Settings saved", "Your preferences have been saved.")

    def reset_preferences(self):
        self.settings = {"density": 120, "fps": 24, "charset": "Standard", "theme": "Blue", "custom_accent": "#789cff"}
        save_settings(self.settings)
        self.sync_settings_to_converter()
        self.apply_theme()
        QMessageBox.information(self, "Reset complete", "Default settings restored.")



    def _finish_close_when_workers_done(self):
        if not self._close_when_workers_done:
            return

        active_workers = [
            worker
            for worker in (self.worker, self.download_worker)
            if worker is not None and worker.isRunning()
        ]
        if not active_workers:
            self._close_when_workers_done = False
            self._exit_after_cancel = False
            self.close()

    def closeEvent(self, event):
        conversion_active = self.worker is not None and self.worker.isRunning()
        download_active = (
            self.download_worker is not None
            and self.download_worker.isRunning()
        )

        if conversion_active:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Conversion is still running")
            dialog.setText("A video is currently being converted.")
            dialog.setInformativeText(
                "Choose whether to wait, cancel the conversion and exit, "
                "or keep the application open."
            )
            wait_button = dialog.addButton(
                "Wait, then Exit", QMessageBox.ButtonRole.AcceptRole
            )
            cancel_button = dialog.addButton(
                "Cancel Conversion & Exit", QMessageBox.ButtonRole.DestructiveRole
            )
            continue_button = dialog.addButton(
                "Continue Converting", QMessageBox.ButtonRole.RejectRole
            )
            dialog.setDefaultButton(continue_button)
            dialog.exec()
            clicked = dialog.clickedButton()

            if clicked not in (wait_button, cancel_button):
                event.ignore()
                return

            event.ignore()
            self._close_when_workers_done = True

            if clicked == cancel_button:
                self._exit_after_cancel = True
                self.cancel_conversion()
            else:
                self._exit_after_cancel = False

            try:
                self.worker.finished.disconnect(
                    self._finish_close_when_workers_done
                )
            except (TypeError, RuntimeError):
                pass
            self.worker.finished.connect(
                self._finish_close_when_workers_done
            )
            self.engine_status.setText(
                "●  CANCELLING BEFORE EXIT"
                if clicked == cancel_button
                else "●  FINISHING CONVERSION BEFORE EXIT"
            )
            return

        if download_active:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Download is still running")
            dialog.setText("A YouTube download is currently in progress.")
            dialog.setInformativeText(
                "Wait for the download to finish before closing, "
                "or keep the application open."
            )
            wait_button = dialog.addButton(
                "Wait, then Exit", QMessageBox.ButtonRole.AcceptRole
            )
            continue_button = dialog.addButton(
                "Continue Downloading", QMessageBox.ButtonRole.RejectRole
            )
            dialog.setDefaultButton(continue_button)
            dialog.exec()

            if dialog.clickedButton() != wait_button:
                event.ignore()
                return

            event.ignore()
            self._close_when_workers_done = True
            try:
                self.download_worker.finished.disconnect(
                    self._finish_close_when_workers_done
                )
            except (TypeError, RuntimeError):
                pass
            self.download_worker.finished.connect(
                self._finish_close_when_workers_done
            )
            self.engine_status.setText("●  FINISHING DOWNLOAD BEFORE EXIT")
            return

        self.player.stop()

        if hasattr(self, "source_player"):
            self.source_player.stop()

        # Keep independent mpvpaper process running.
        event.accept()
