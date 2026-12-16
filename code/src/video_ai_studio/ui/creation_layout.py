"""Three short creation steps with one primary action and optional advanced tools."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from video_ai_studio.domain.creation import STYLES
from video_ai_studio.providers.lumreels import MODES


def fold(d, key):
    box = QGroupBox()
    d._bindings.append((box.setTitle, key))
    box.setCheckable(True)
    box.setChecked(False)
    body = QWidget()
    outer = QVBoxLayout(box)
    outer.setContentsMargins(9, 8, 9, 5)
    outer.addWidget(body)
    body.hide()
    box.setMaximumHeight(42)
    box.toggled.connect(body.setVisible)
    box.toggled.connect(lambda opened: box.setMaximumHeight(16777215 if opened else 42))
    return box, body


def secondary(button):
    button.setProperty("variant", "secondary")
    return button


def scroll_page(widget):
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setWidget(widget)
    return scroll


def build_creation_layout(d):
    d.resize(980, 760)
    d.setMinimumSize(720, 520)
    outer = QVBoxLayout(d)
    toolbar = QHBoxLayout()
    title = d.label("creation.simple_title")
    title.setStyleSheet("font-size:20px;font-weight:600;")
    toolbar.addWidget(title, 1)
    d.draft_note = d.label("creation.auto_save")
    d.draft_note.setObjectName("sectionHint")
    toolbar.addWidget(d.draft_note)
    d.project_menu = QMenu(d)
    d.project_button = secondary(d.button("creation.project_menu", lambda: None))
    d.project_button.setMenu(d.project_menu)
    toolbar.addWidget(d.project_button)
    for attr, key, callback in (
        ("new_button", "creation.new", d._new),
        ("open_button", "creation.open", d._open),
        ("save_button", "creation.save", d._save_as),
    ):
        action = d.project_menu.addAction("")
        action.triggered.connect(callback)
        d._bindings.append((action.setText, key))
        setattr(d, attr, action)
    d.episode_new = d.project_menu.addAction("")
    d.episode_new.triggered.connect(lambda: d._apply_series(new=True))
    d._bindings.append((d.episode_new.setText, "series.new_episode"))
    d.series_apply = d.project_menu.addAction("")
    d.series_apply.triggered.connect(lambda: d._apply_series(new=False))
    d._bindings.append((d.series_apply.setText, "series.apply"))
    d.project_menu.addSeparator()
    recent_widget = QWidget()
    recent_form = QFormLayout(recent_widget)
    d.recent = QComboBox()
    recent_form.addRow(d.label("creation.recent_short"), d.recent)
    recent_action = QWidgetAction(d.project_menu)
    recent_action.setDefaultWidget(recent_widget)
    d.project_menu.addAction(recent_action)
    outer.addLayout(toolbar)
    d.tabs = QTabWidget()
    outer.addWidget(d.tabs, 1)

    # Step 1: choose a template and optional series. Installation is only disclosed on demand.
    setup = QWidget()
    setup_layout = QVBoxLayout(setup)
    setup_layout.addWidget(d.label("creation.setup_hint"))
    mode_row = QHBoxLayout()
    mode_row.addWidget(d.label("creation.kind"))
    d.mode = QComboBox()
    for mode in ("images", "animation2d", "animation3d"):
        d.mode.addItem(d.text("animation.mode." + mode), mode)
    mode_row.addWidget(d.mode, 1)
    setup_layout.addLayout(mode_row)
    template_row = QHBoxLayout()
    d.template_preview = QLabel()
    d.template_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
    d.template_preview.setFixedSize(112, 158)
    template_row.addWidget(d.template_preview)
    detail = QVBoxLayout()
    d.template_note = QLabel()
    d.template_note.setWordWrap(True)
    d.template_note.setTextFormat(Qt.TextFormat.PlainText)
    detail.addWidget(d.template_note)
    d.template_button = secondary(d.button("template.gallery", d._templates))
    detail.addWidget(d.template_button)
    detail.addStretch()
    template_row.addLayout(detail, 1)
    setup_layout.addLayout(template_row)
    d.series_box = QGroupBox()
    d._bindings.append((d.series_box.setTitle, "creation.series_optional"))
    series_layout = QVBoxLayout(d.series_box)
    series_row = QHBoxLayout()
    d.series_choice = QComboBox()
    series_row.addWidget(d.series_choice, 1)
    d.series_editor_button = secondary(d.button("creation.characters", d._edit_series))
    series_row.addWidget(d.series_editor_button)
    series_layout.addLayout(series_row)
    d.series_note = QLabel()
    d.series_note.setWordWrap(True)
    d.series_note.setTextFormat(Qt.TextFormat.PlainText)
    series_layout.addWidget(d.series_note)
    setup_layout.addWidget(d.series_box)
    d.series_choice.currentIndexChanged.connect(d.refresh)

    d.runtime_box, runtime_body = fold(d, "creation.tools_fold")
    runtime_layout = QVBoxLayout(runtime_body)
    d.animation_note = QLabel()
    d.animation_note.setWordWrap(True)
    runtime_layout.addWidget(d.animation_note)
    runtime_row = QHBoxLayout()
    d.animation_install = secondary(d.button("animation.install", d._install_motion))
    d.animation_check = secondary(d.button("motion.check", d._check_motion))
    runtime_row.addWidget(d.animation_install)
    runtime_row.addWidget(d.animation_check)
    runtime_layout.addLayout(runtime_row)
    d.image_settings_button = secondary(d.button("art.settings", d._image_settings))
    runtime_layout.addWidget(d.image_settings_button)
    setup_layout.addWidget(d.runtime_box)

    d.profile_box, d.profile_body = fold(d, "creation.appearance_fold")
    profile = QFormLayout(d.profile_body)
    d.profile_form = profile
    d.profiles, d.style, d.motion = QComboBox(), QComboBox(), QComboBox()
    d.profile_name, d.color, d.logo, d.cta = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
    d.profile_name.setMaxLength(80)
    d.color.setMaxLength(7)
    d.logo.setReadOnly(True)
    d.cta.setMaxLength(200)
    for code in STYLES:
        d.style.addItem(d.text("creation.style." + code), code)
    for code in MODES:
        d.motion.addItem(d.text("motion." + code), code)
    d.motion.addItem(d.text("motion.template"), "template")
    d.motion_install = secondary(d.button("motion.install", d._install_motion))
    d.motion_check = secondary(d.button("motion.check", d._check_motion))
    motion_row = QHBoxLayout()
    motion_row.addWidget(d.motion_install)
    motion_row.addWidget(d.motion_check)
    d.logo_row = QHBoxLayout()
    d.logo_row.addWidget(d.logo)
    d.logo_row.addWidget(secondary(d.button("workflow.file", d._logo)))
    d.logo_row.addWidget(secondary(d.button("image_video.clear", lambda: d.logo.clear())))
    d.aspect, d.size = QComboBox(), QComboBox()
    d.aspect.addItems(["9:16", "16:9", "1:1"])
    for size in (480, 720, 1080):
        d.size.addItem(str(size), size)
    for key, widget in (
        ("creation.saved_profile", d.profiles),
        ("creation.profile_name", d.profile_name),
        ("creation.style", d.style),
        ("motion.label", d.motion),
        ("creation.color", d.color),
        ("creation.logo", d.logo_row),
        ("content.cta", d.cta),
        ("creation.aspect", d.aspect),
        ("creation.size", d.size),
    ):
        profile.addRow(d.label(key), widget)
    profile.addRow(secondary(d.button("creation.save_profile", d._save_profile)))
    profile.addRow(motion_row)
    profile.addRow(d.label("motion.hint"))
    setup_layout.addWidget(d.profile_box)
    setup_layout.addStretch()
    d.tabs.addTab(scroll_page(setup), "")

    # Step 2: the actual content gets the space previously occupied by controls.
    content = QWidget()
    body = QVBoxLayout(content)
    d.selection_summary = QLabel()
    d.selection_summary.setWordWrap(True)
    d.selection_summary.setTextFormat(Qt.TextFormat.PlainText)
    d.selection_summary.setObjectName("sectionHint")
    body.addWidget(d.selection_summary)
    d.title = QLineEdit()
    d.title.setMaxLength(200)
    body.addWidget(d.label("creation.name"))
    body.addWidget(d.title)
    body.addWidget(d.label("creation.brief"))
    d.brief = QPlainTextEdit()
    d.brief.setMinimumHeight(150)
    body.addWidget(d.brief, 1)
    compact = QHBoxLayout()
    d.language = QComboBox()
    for code in ("vi", "en", "zh"):
        d.language.addItem(d.text("target." + code), code)
    d.seconds = QSpinBox()
    d.seconds.setRange(15, 180)
    d.seconds.setSuffix(" s")
    compact.addWidget(d.label("creation.seconds"))
    compact.addWidget(d.seconds)
    compact.addSpacing(12)
    compact.addWidget(d.label("creation.language"))
    compact.addWidget(d.language)
    compact.addStretch()
    d.voice_button = secondary(d.button("creation.voice_short", d._voice))
    compact.addWidget(d.voice_button)
    body.addLayout(compact)
    d.facts_box, facts_body = fold(d, "creation.facts_optional")
    facts_layout = QVBoxLayout(facts_body)
    d.facts = QPlainTextEdit()
    d.facts.setMaximumHeight(100)
    facts_layout.addWidget(d.facts)
    d.product_images_button = secondary(d.button("creation.product_images", d._product_images))
    facts_layout.addWidget(d.product_images_button)
    body.addWidget(d.facts_box)
    d.source_note = QLabel()
    d.source_note.setWordWrap(True)
    d.source_note.setTextFormat(Qt.TextFormat.PlainText)
    body.addWidget(d.source_note)
    d.local_note = d.label("creation.local_hint")
    d.local_note.setObjectName("sectionHint")
    runtime_layout.addWidget(d.local_note)
    d.tabs.addTab(scroll_page(content), "")

    # Step 3: preview and changes. Detailed manual tools remain in a closed panel.
    editor = QWidget()
    layout = QVBoxLayout(editor)
    d.scene_note = d.label("creation.review_hint")
    layout.addWidget(d.scene_note)
    preview_row = QHBoxLayout()
    d.image_preview = QLabel()
    d.image_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
    d.image_preview.setFixedSize(145, 105)
    preview_row.addWidget(d.image_preview)
    d.review_summary = QLabel()
    d.review_summary.setWordWrap(True)
    d.review_summary.setTextFormat(Qt.TextFormat.PlainText)
    preview_row.addWidget(d.review_summary, 1)
    d.preview_button = secondary(d.button("creation.watch", d._preview))
    preview_row.addWidget(d.preview_button)
    layout.addLayout(preview_row)
    d.table = QTableWidget(0, 6)
    d.table.setMinimumHeight(135)
    d.table.setWordWrap(False)
    d.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    d.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
    d.table.horizontalHeader().setStretchLastSection(True)
    for column, width in ((0, 120), (1, 270), (2, 170), (3, 140), (4, 180), (5, 90)):
        d.table.setColumnWidth(column, width)
    d.table.horizontalHeader().moveSection(5, 1)
    layout.addWidget(d.table, 1)
    d.manual_box, manual_body = fold(d, "creation.manual_fold")
    manual_layout = QVBoxLayout(manual_body)
    row = QHBoxLayout()
    d.photo_buttons = []
    for key, callback in (
        ("creation.add_scene", d._add),
        ("creation.remove_scene", d._remove),
        ("creation.up", lambda: d._move(-1)),
        ("creation.down", lambda: d._move(1)),
        ("creation.scene_image", d._image),
        ("creation.clear_image", d._clear_image),
    ):
        button = secondary(d.button(key, callback))
        row.addWidget(button)
        if key in {"creation.scene_image", "creation.clear_image"}:
            d.photo_buttons.append(button)
    manual_layout.addLayout(row)
    row = QHBoxLayout()
    d.images_button = secondary(d.button("art.generate_all", d._generate_images))
    d.image_regenerate = secondary(
        d.button("art.regenerate", lambda: d._generate_images(selected=True))
    )
    d.actions_button = secondary(d.button("animation.edit_actions", d._edit_actions))
    for button in (d.images_button, d.image_regenerate, d.actions_button):
        row.addWidget(button)
    manual_layout.addLayout(row)
    row = QHBoxLayout()
    d.generate_button = secondary(d.button("creation.generate", d._generate))
    d.auto_button = secondary(d.button("art.auto_storyboard", d._auto_storyboard))
    row.addWidget(d.generate_button)
    row.addWidget(d.auto_button)
    manual_layout.addLayout(row)
    d.approved = QCheckBox()
    d._bindings.append((d.approved.setText, "creation.approve_script"))
    manual_layout.addWidget(d.approved)
    row = QHBoxLayout()
    d.render_button = secondary(d.button("creation.render", d._render))
    d.use_button = secondary(d.button("creation.finalize", d._finalize))
    row.addWidget(d.render_button)
    row.addWidget(d.use_button)
    manual_layout.addLayout(row)
    layout.addWidget(d.manual_box)
    d.post_box, post_body = fold(d, "creation.post_fold")
    form = QFormLayout(post_body)
    d.caption, d.hashtags = QPlainTextEdit(), QLineEdit()
    d.caption.setMaximumHeight(80)
    d.hashtags.setMaxLength(500)
    form.addRow(d.label("publish.caption"), d.caption)
    form.addRow(d.label("publish.hashtags"), d.hashtags)
    layout.addWidget(d.post_box)
    d.tabs.addTab(scroll_page(editor), "")
    d.table.itemSelectionChanged.connect(d._scene_preview)
    d.table.itemSelectionChanged.connect(d.refresh)

    d.status = QLabel()
    d.status.setWordWrap(True)
    d.status.setTextFormat(Qt.TextFormat.PlainText)
    outer.addWidget(d.status)
    d.progress = QProgressBar()
    outer.addWidget(d.progress)
    footer = QHBoxLayout()
    d.back_button = secondary(d.button("creation.back", d._previous_step))
    footer.addWidget(d.back_button)
    d.recovery_button = secondary(d.button("creation.prepare_tools", d._show_tools))
    footer.addWidget(d.recovery_button)
    footer.addStretch()
    d.stop_button = secondary(d.button("workflow.cancel", d.stop_task))
    footer.addWidget(d.stop_button)
    d.primary_button = d.button("creation.next", d._primary)
    d.primary_button.setProperty("variant", "primary")
    d.primary_button.setMinimumWidth(200)
    footer.addWidget(d.primary_button)
    d.close_button = secondary(d.button("publish.close", d.reject))
    footer.addWidget(d.close_button)
    outer.addLayout(footer)
    d.tabs.currentChanged.connect(d._step_changed)
