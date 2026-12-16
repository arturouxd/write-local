# Design source of truth
`design-prototype.html` (Arturo approved 2026-12-16) is the visual source of truth.
Implement its HTML/CSS exactly: logo, typography, colors, spacing, map, two-column
hero, two-panel workspace, numbered steps, Business/Developers/Contribute, mobile.
Presentation separate from functionality: checker, database, reviewer, API, MCP stay.
`preview.html` = prototype connected to real /localize + reviewer link. Arturo
approved it 2026-12-16; it became `index.html` in v42, functional integrity v43.
`tools/build_web.py` copies preview.html to index.html and must not overwrite the
approved design on data updates. Edit preview.html, then run build_web.py.
Never present demonstration data as a real assessment: Contribute preview words
are labeled preview and not sent; real missions are reviewer.html. Business bulk
is planned, labeled as such. Developers doors (API/MCP/Skill) are live.
