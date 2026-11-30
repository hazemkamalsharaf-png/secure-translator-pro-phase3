# Design System — Secure Translator Pro 2.1.0

The interface is built with CustomTkinter and one small design system. Every
visual decision lives in `ui/theme.py`, every reusable shell in
`ui/components/`, and every visible string in `ui/strings.py`. This document
describes the rules so new screens stay consistent.

---

## 1. Principles

1. **Calm, literary, private.** Deep navy surfaces, a single indigo accent, and
   generous whitespace. The text — not the chrome — is the hero.
2. **One source of truth.** Widgets never hard-code a colour, radius or font.
   They ask `theme` (tokens) or use a component.
3. **Light and dark are equal citizens.** Colours are passed as
   `(light, dark)` pairs, so `ctk.set_appearance_mode()` restyles everything.
4. **RTL is expected.** Arabic is a first-class target: the app loads IBM Plex
   Sans Arabic and Word output sets paragraph `bidi` for Arabic.
5. **No dead ends.** Loading, empty, error and success states are designed for
   every flow.

---

## 2. Colour tokens

Defined in `THEMES` (`ui/theme.py`). Access with `token_pair("name")` for
widgets (automatic swap) or `theme.color("name")` for a resolved value.

### Surfaces

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | `#f4f6fb` | `#0a0f1e` | Page background |
| `bg_alt` | `#eef1f8` | `#0d1426` | Alternate page bands |
| `surface` | `#ffffff` | `#121a2e` | Cards |
| `surface_hover` | `#f1f4fa` | `#19233c` | Row hover / zebra rows |
| `surface_active` | `#e8ecf6` | `#202c49` | Pressed / selected |
| `elevated` | `#ffffff` | `#16203a` | Popovers, elevated cards |
| `input` | `#fbfcff` | `#0e1629` | Entry, combo, text box |
| `border` | `#dde3ee` | `#243153` | Card and input border |
| `border_strong` | `#c9d2e3` | `#324263` | Emphasised border |
| `border_light` | `#eaeef6` | `#1c2742` | Inner dividers |

### Brand and status

| Token | Light | Dark | Use |
|---|---|---|---|
| `primary` | `#4f46e5` | `#6366f1` | Primary action, active nav |
| `primary_hover` | `#4338ca` | `#818cf8` | Hover |
| `primary_soft` | `#eef2ff` | `#1e1b4b` | Badge / icon chip background |
| `primary_text` | `#3730a3` | `#c7d2fe` | Text on soft primary |
| `accent` | `#0ea5e9` | `#38bdf8` | Informational accents |
| `success` | `#15803d` | `#4ade80` | Completed |
| `warning` | `#b45309` | `#fbbf24` | Cancelled / attention |
| `danger` | `#dc2626` | `#f87171` | Errors and destructive actions |
| `info` | `#0369a1` | `#7dd3fc` | Neutral information |

### Text

| Token | Light | Dark | Use |
|---|---|---|---|
| `text` | `#0f172a` | `#f8fafc` | Primary text |
| `text_secondary` | `#475569` | `#cbd5e1` | Body / labels |
| `text_muted` | `#6b7a90` | `#94a3b8` | Captions, hints |
| `text_on_primary` | `#ffffff` | `#ffffff` | Text on filled buttons |

### Sidebar

The rail is dark in both themes: `sidebar_bg` `#0f172a`/`#070c19`,
`sidebar_active` `#1e293b`/`#1b2540`, `sidebar_hover`, `sidebar_icon`
`#94a3b8`/`#8fa0ba`.

---

## 3. Typography

IBM Plex Sans Arabic is registered at startup from
`data/assets/fonts/`. It covers Latin and Arabic; when it cannot be loaded the
manager falls back to Segoe UI / Helvetica Neue / Noto Sans.

| Name | Size | Weight | Use |
|---|---|---|---|
| `mega` | 30 | bold | Not used yet |
| `display` | 26 | bold | Hero title, percentage |
| `heading` | 22 | bold | Page title (top bar) |
| `subhead` | 16 | bold | Dialog title, empty-state title |
| `card_title` | 14 | bold | Card header |
| `section` | 12 | bold | Section labels |
| `body` | 13 | normal | Body copy |
| `label_bold` | 13 | bold | Buttons, row titles |
| `small` | 11 | normal | Hints, metadata |
| `small_bold` | 11 | bold | Captions, badges |
| `muted` | 12 | normal | Secondary helper copy |

Font sizes are multiplied by `ThemeManager.scale` (`ui_scale` in config:
`Compact 0.92`, `Default 1.0`, `Large 1.12`). The scale is applied at launch.

```python
label = ctk.CTkLabel(parent, text="Model", font=theme.ctk_font("small_bold"))
```

---

## 4. Spacing and radii

| Token | Value |
|---|---|
| `SPACING` | 4, 8, 12, 16, 20, 24, 32 |
| `PAD.sm/md/lg/xl` | 10, 16, 22, 30 |
| `RADIUS.sm/md/lg/xl/pill` | 8, 12, 16, 22, 999 |

Rules of thumb:

- Page padding: 28 px on each side, 22 px top, 30 px bottom.
- Gap between cards: 14 px.
- Card internal padding: 16 px (`padding="md"`), header divider 1 px.
- Buttons: 38–40 px tall, radius `sm`; icon buttons 30–32 px.
- Inputs: 38 px tall, radius `sm`, 1 px border.
- Sidebar: 248 px wide, nav rows 44 px tall.

---

## 5. Components

All in `ui/components/`.

### `Card`

```python
card = Card(parent, "Source document", "TXT or DOCX — up to 20 MB")
card.grid(row=0, column=0, sticky="ew")
card.body_frame  # put content here
card.add_action_button("Reset", self.reset, "refresh")
```

- 1 px `border`, radius `lg`, `surface` background.
- Optional title + subtitle + header action slot.
- `set_title()` / `set_subtitle()` for live status cards (used by the run card).

### Buttons (`button.py`)

| Class | Variant | Use |
|---|---|---|
| `PrimaryButton` | filled `primary` | One main action per view |
| `SecondaryButton` | outlined surface | Secondary actions |
| `SubtleButton` | filled `surface_hover` | Dense toolbars |
| `GhostButton` | transparent | Row actions, tertiary |
| `DangerButton` | filled `danger` | Destructive confirm |
| `DangerGhostButton` | transparent red | Delete |

All accept `icon_name` and `set_loading(bool)`. Icons are 17 px, rendered at
runtime, and follow light/dark mode.

### `StatTile`

Three-up metadata strip on the workspace: caption, value and a soft icon chip.

### `StatusBadge` / `Pill`

- `StatusBadge(state, text)` states: `idle`, `running`, `done`, `error`,
  `cancelled`, `pending`.
- `Pill` is an icon + label chip for metadata.

### `Toast`

In-window, stacked, top-right notifications. Never a separate OS window.

```python
Toast(self).show("Saved", "Settings saved.", "success")
```

Kinds: `success`, `error`, `warning`, `info`.

### `ConfirmDialog` / `FormDialog`

Modal, centred, focus-trapped, `Esc` cancels and `Enter` confirms.
`ConfirmDialog.ask(parent, title, message, confirm_text="Delete", danger=True)`
returns `bool`. `FormDialog.ask(...)` returns a dict or `None`.

### `NavItem`

Sidebar row with accent bar, drawn icon, hover and active states. The sidebar
is dark in both modes, so icon colours are fixed rather than token pairs.

### Icons

`ui/icon_factory.py` draws everything with Pillow at 8× and downsamples. Add a
new icon by writing a `_name(draw, size, color)` function and registering it in
`_DRAWERS`; then use `icon_image("name", "text_muted", 18)`. No PNG assets are
required, and icons stay crisp on HiDPI screens.

---

## 6. Theming rules

- Use `token_pair("surface")`, never `"#ffffff"`.
- Use `theme.ctk_font("body")`, never `ctk.CTkFont(size=13)`.
- Use `theme.radius("md")`, never a literal `12`.
- Rebuild only what cannot follow a token pair: programmatically drawn images
  and whole-window layouts. `ctk.set_appearance_mode()` handles the rest.
- Strings go through `t("key")` in `ui/strings.py`. Format with
  `t("key", count=3)`.

### Theme switching

`Sidebar.toggle_theme()` → `ThemeManager.set_mode()` +
`sync_appearance()` → `MainWindow.on_theme_change()` persists `theme_mode`.
Settings' appearance card calls the same path, so the sidebar and settings
never disagree.

---

## 7. Layout shell

```
┌──────────────┬─────────────────────────────────────────────┐
│ Sidebar 248  │ Top bar 72: page title + subtitle, F1, ver.  │
│              ├─────────────────────────────────────────────┤
│ Workspace    │ Active tab (scrollable page)                 │
│  Translation │  28 px side padding, cards 14 px apart      │
│  Glossary    │                                             │
│ System       │                                             │
│  Settings    │                                             │
│  About       │                                             │
│ Theme switch │                                             │
└──────────────┴─────────────────────────────────────────────┘
```

- Workspace pages use a `CTkScrollableFrame` with a `wrapper` frame packed at
  28 px, capped to 900 px on Settings and 860 px on About.
- Translation uses two columns (3:2). Below 980 px it stacks into one column.
- The top bar shows the page title, a one-line subtitle, an `F1` button and the
  version pill.

---

## 8. Interaction and accessibility

- Every action has a hover state; destructive ones are red and confirmed.
- `Enter` confirms dialogs, `Esc` cancels or stops a translation.
- Global shortcuts: `Ctrl+1…4`, `Ctrl+O`, `Ctrl+Enter`, `Esc`, `Ctrl+S`,
  `Ctrl+Shift+L`, `F1`.
- Text contrast targets WCAG AA: `text` on `surface` and
  `sidebar_fg` on `sidebar_bg` exceed 7:1; muted text is reserved for
  secondary information.
- Do not encode meaning in colour alone: badges and toasts include a label and
  an icon.
- Long-running work always shows progress, elapsed time and a cancel path.

---

## 9. File map

```
ui/
├── theme.py             tokens, fonts, ThemeManager, sync_appearance
├── strings.py           every visible string + t()
├── icon_factory.py      vector icon drawing
├── asset_path.py        compatibility shim over paths.py
├── main_window.py       shell, top bar, shortcuts, close handling
├── sidebar.py           brand, grouped nav, theme switch
├── help_dialog.py       F1 shortcut sheet
├── components/
│   ├── button.py  card.py  badge.py  stat.py
│   ├── dialog.py  toast.py  icon.py   nav_item.py
│   └── section_header.py
└── tabs/
    ├── translation_tab.py
    ├── glossary_tab.py
    ├── settings_tab.py
    └── about_tab.py
```

See `docs/ARCHITECTURE.md` for the engine and data layers.
