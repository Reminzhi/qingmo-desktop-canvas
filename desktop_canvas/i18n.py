"""Small runtime translation table for user-visible interface text."""

from __future__ import annotations


SUPPORTED_LANGUAGES = ("zh_CN", "en_US")
DEFAULT_LANGUAGE = "zh_CN"
_current_language = DEFAULT_LANGUAGE


_TRANSLATIONS: dict[str, dict[str, str]] = {
    "app.name": {"zh_CN": "轻墨桌面画布", "en_US": "QingMo Desktop Canvas"},
    "app.toolbar_title": {"zh_CN": "轻墨工具栏", "en_US": "QingMo Toolbar"},
    "app.settings_title": {"zh_CN": "轻墨桌面画布设置", "en_US": "QingMo Desktop Canvas Settings"},

    "toolbar.custom_color": {"zh_CN": "自定义画笔颜色", "en_US": "Custom pen color"},
    "toolbar.pen_width": {"zh_CN": "画笔粗细 {width:g}", "en_US": "Pen width {width:g}"},
    "toolbar.mode_tip": {"zh_CN": "在“书写”和“浏览穿透”之间切换", "en_US": "Switch between drawing and browsing"},
    "toolbar.mode_draw": {"zh_CN": "书写中 · 切换穿透", "en_US": "Drawing · Switch to browse"},
    "toolbar.mode_browse": {"zh_CN": "浏览穿透 · 切回书写", "en_US": "Browsing · Back to drawing"},
    "toolbar.drag": {"zh_CN": "按住拖动工具栏", "en_US": "Drag to move the toolbar"},
    "toolbar.color_blue": {"zh_CN": "蓝色画笔", "en_US": "Blue pen"},
    "toolbar.color_red": {"zh_CN": "红色画笔", "en_US": "Red pen"},
    "toolbar.color_green": {"zh_CN": "绿色画笔", "en_US": "Green pen"},
    "toolbar.color_orange": {"zh_CN": "橙色画笔", "en_US": "Orange pen"},
    "toolbar.color_black": {"zh_CN": "墨黑画笔", "en_US": "Black pen"},
    "toolbar.undo": {"zh_CN": "撤销上一笔", "en_US": "Undo last stroke"},
    "toolbar.redo": {"zh_CN": "重做上一笔", "en_US": "Redo last stroke"},
    "toolbar.clear": {"zh_CN": "清空画布（可撤销）", "en_US": "Clear canvas (undoable)"},
    "toolbar.rect_erase": {"zh_CN": "框选擦除：拖动选择要清除的区域", "en_US": "Erase selection: drag a rectangle"},
    "toolbar.settings": {"zh_CN": "设置快捷键与启动选项", "en_US": "Shortcuts and startup settings"},
    "toolbar.hide": {"zh_CN": "隐藏画布并保留墨迹", "en_US": "Hide canvas and keep ink"},
    "toolbar.color_dialog": {"zh_CN": "选择画笔颜色", "en_US": "Choose pen color"},
    "toolbar.mode_hotkey": {
        "zh_CN": "切换书写 / 浏览穿透（{hotkey}）\n书写时可直接用滚轮滚动下方内容；右键单击删整笔，按住右键拖动局部擦除",
        "en_US": "Switch drawing / browsing ({hotkey})\nScroll the wheel while drawing. Right-click to delete a stroke; hold and drag to erase part of it.",
    },

    "settings.capture_prompt": {"zh_CN": "请按下新的快捷键…", "en_US": "Press the new shortcut…"},
    "settings.capture_invalid": {
        "zh_CN": "请按字母、数字、功能键或方向键，并配合修饰键",
        "en_US": "Use a letter, number, function key or arrow with a modifier",
    },
    "settings.eyebrow": {"zh_CN": "QINGMO  /  SETTINGS", "en_US": "QINGMO  /  SETTINGS"},
    "settings.title": {"zh_CN": "随时唤出你的透明画布", "en_US": "Summon your transparent canvas anytime"},
    "settings.subtitle": {
        "zh_CN": "点击快捷键输入框后，直接按下你想要的组合键。设置会立即生效并自动保存。",
        "en_US": "Select a shortcut field and press the keys you want. Shortcut changes take effect and save immediately.",
    },
    "settings.canvas_title": {"zh_CN": "唤出 / 隐藏画布", "en_US": "Show / hide canvas"},
    "settings.canvas_help": {
        "zh_CN": "在任何网页、文档或软件上方显示画布；再次按下则隐藏。",
        "en_US": "Show the canvas over any webpage, document or app. Press again to hide it.",
    },
    "settings.mode_title": {"zh_CN": "切换书写 / 浏览穿透", "en_US": "Switch drawing / browse-through"},
    "settings.mode_help": {
        "zh_CN": "浏览穿透时，仍可滚动和点击下方内容，画布上的墨迹会保留。",
        "en_US": "In browse-through mode, clicks and scrolling reach the content below while ink stays visible.",
    },
    "settings.language_label": {"zh_CN": "显示语言", "en_US": "Display language"},
    "settings.language_help": {
        "zh_CN": "更改后请退出并重新打开程序。",
        "en_US": "Quit and reopen the app after changing this option.",
    },
    "settings.follow_wheel": {
        "zh_CN": "画布墨迹随鼠标滚轮移动",
        "en_US": "Move canvas ink with mouse-wheel scrolling",
    },
    "settings.follow_wheel_help": {
        "zh_CN": "开启后，滚动下方网页或文档时，已有标记会一起移动；可在使用中随时切换。",
        "en_US": "When enabled, existing marks move with the webpage or document as you scroll. This can be toggled at any time.",
    },
    "settings.auto_start": {"zh_CN": "打开 Windows 后自动在后台运行", "en_US": "Start in the background after signing in to Windows"},
    "settings.auto_start_tip": {
        "zh_CN": "开机后不弹出画布，只需按下你设置的快捷键即可唤出。",
        "en_US": "Starts hidden. Use your configured shortcut to summon the canvas.",
    },
    "settings.shortcut_hint": {
        "zh_CN": "建议使用 Ctrl、Alt、Shift 加字母或数字；单独的 F1–F24 功能键也可以。",
        "en_US": "Use Ctrl, Alt or Shift with a letter or number. Standalone F1–F24 keys are also supported.",
    },
    "settings.cancel": {"zh_CN": "取消", "en_US": "Cancel"},
    "settings.save": {"zh_CN": "保存并生效", "en_US": "Save changes"},
    "settings.duplicate": {
        "zh_CN": "两个功能不能使用同一个快捷键，请为其中一个设置其他组合。",
        "en_US": "The two actions cannot use the same shortcut. Choose another combination.",
    },
    "settings.language_saved": {
        "zh_CN": "显示语言已保存。请退出并重新打开程序后生效。",
        "en_US": "Display language saved. Quit and reopen the app to apply it.",
    },

    "tray.hide": {"zh_CN": "隐藏画布", "en_US": "Hide canvas"},
    "tray.show": {"zh_CN": "显示画布", "en_US": "Show canvas"},
    "tray.mode_browse": {"zh_CN": "切换到浏览穿透", "en_US": "Switch to browse-through"},
    "tray.mode_draw": {"zh_CN": "切换到书写模式", "en_US": "Switch to drawing mode"},
    "tray.settings": {"zh_CN": "快捷键与设置…", "en_US": "Shortcuts and settings…"},
    "tray.quit": {"zh_CN": "退出轻墨桌面画布", "en_US": "Quit QingMo Desktop Canvas"},
    "tray.tooltip": {"zh_CN": "{app} · {hotkey}", "en_US": "{app} · {hotkey}"},
    "message.hotkey_failed": {"zh_CN": "快捷键注册失败", "en_US": "Shortcut registration failed"},
    "message.hotkey_failed_help": {
        "zh_CN": "请点击工具栏右上角齿轮更换快捷键。",
        "en_US": "Open the gear menu on the toolbar and choose another shortcut.",
    },
    "message.autostart_failed": {"zh_CN": "开机启动设置失败", "en_US": "Startup setting failed"},

    "hotkey.unknown": {"zh_CN": "未知快捷键动作：{actions}", "en_US": "Unknown shortcut actions: {actions}"},
    "hotkey.duplicate": {"zh_CN": "两个功能不能使用同一个快捷键。", "en_US": "The two actions cannot use the same shortcut."},
    "hotkey.occupied": {"zh_CN": "该组合键可能已被其他程序占用", "en_US": "The combination may already be used by another app"},
    "hotkey.register_failed": {"zh_CN": "无法注册快捷键 {hotkey}：{reason}", "en_US": "Cannot register shortcut {hotkey}: {reason}"},

    "autostart.enable": {"zh_CN": "开启", "en_US": "enable"},
    "autostart.disable": {"zh_CN": "关闭", "en_US": "disable"},
    "autostart.failed": {"zh_CN": "无法{action}开机启动：{error}", "en_US": "Cannot {action} startup: {error}"},

    "shortcut.empty": {"zh_CN": "快捷键不能为空", "en_US": "Shortcut cannot be empty"},
    "shortcut.unsupported_key": {"zh_CN": "不支持的按键：{key}", "en_US": "Unsupported key: {key}"},
    "shortcut.unsupported_modifier": {"zh_CN": "不支持的修饰键：{modifier}", "en_US": "Unsupported modifier: {modifier}"},
    "shortcut.standalone": {
        "zh_CN": "单独按键容易影响正常输入，请至少配合 Ctrl、Alt、Shift 或 Win 使用",
        "en_US": "Use a modifier such as Ctrl, Alt, Shift or Win to avoid interfering with normal typing",
    },
}


def normalize_language(language: str | None) -> str:
    return language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def set_language(language: str | None) -> None:
    global _current_language
    _current_language = normalize_language(language)


def get_language() -> str:
    return _current_language


def tr(key: str, **values) -> str:
    entry = _TRANSLATIONS.get(key)
    if entry is None:
        return key
    text = entry[_current_language]
    return text.format(**values) if values else text

