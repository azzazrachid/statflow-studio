# FAQ

**Is StatFlow free?** Yes — free and open-source (AGPL-3.0 with a plugin exception).

**Do I need Python or R?** No. Everything needed is inside the installer.

**Do I need internet?** No. (Only the very first install on an old Windows 10 may download WebView2.)

**Windows says the app is from an "unknown publisher".** The installer is not code-signed yet; see
[Download → SmartScreen](download.md#windows-protected-your-pc-smartscreen).

**My CSV shows only one column.** Your file probably uses `;` as separator. Open *Advanced settings* of
Read CSV and choose `;` (and `,` as decimal mark if numbers look like `12,5`).

**Arabic or French characters look wrong.** Set *Text encoding* to `auto` (default) or try `cp1256`
(Arabic Windows) / `cp1252` (French Windows).

**Where are the statistical tests?** They arrive in v0.2.0 ([roadmap](roadmap.md)).

**Can I use StatFlow in French or Arabic?** Yes — choose the language in the toolbar. Menus, node names,
settings, help and the sentences of results switch at once (nothing is recomputed); Arabic uses a
right-to-left layout. Report titles, table headers, check labels, warnings and chart titles are still
English, and numbers keep the dot decimal (as in APA style).
