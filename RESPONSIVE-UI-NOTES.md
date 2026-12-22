ASCII Converter v1.0.0-alpha.2 — Responsive UI notes

Changes:
- Responsive sidebar: full navigation, compact navigation, icon rail.
- Dashboard cards stack vertically when the window is compact.
- Converter configuration and render cards stack vertically on compact widths.
- Source import and YouTube controls stack vertically on narrow widths.
- Wallpaper controls and settings actions reflow on narrow widths.
- Each page has a scroll viewport so short windows do not clip content.
- Inactive QVideoWidget surfaces are hidden during navigation to prevent native video surfaces from overlaying other pages.

Validation:
- Python syntax compilation.
- Existing architecture test suite.
- Runtime GUI validation still required on a machine with PySide6 and a desktop session.
