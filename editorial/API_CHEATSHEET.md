# Editorial Core API Cheatsheet

Canvas `W = 1280`, `H = 720`, `fps = 24`, Ursprung unten links `(0, 0)`, sRGB.
Farben, Fonts und Asset-Pfade kommen aus `EDITORIAL_THEME` (`brand/theme.json` -> Fallback `themes/demo/theme.json`).

## Hintergründe (`ctx.draw(bg, in: CGRect(x: 0, y: 0, width: W, height: H))`)
- `bgFlat` (flache Theme-Basis) · `bgPlain` (sanfter Radial-Verlauf) · `bgHalo` (Radial + heller Fokus) · `bgEspresso` (dunkel für Terminal-Szenen) · `drawPrintBackground(ctx)` (Papierkorn + Punktraster)

## Theme-Farben & Schriften
- **Farben:** `bgBase`, `bgLight`, `bgDark`, `paperCream`, `paperEdge`, `paperShadow`, `inkBlack`, `inkMuted`, `accentColor` (`coralAccent`), `charAccent` (`charBlue`), `redMarker`, `yellowSticky`, `greenOk`, `pinkAlert`, `termBg`, `termHeader`, `espressoBg`, `col(r, g, b, a = 1.0)`
- **Fonts:** `fontDisplay`, `fontItalic`, `fontHeading`, `fontMono`, `fontMonoRegular`, `fontImpact`

## Easing & Kamera
- `clamp01(x)`, `easeOut(x)`, `easeIn(x)`, `easeInOut(x)`, `easeBack(x)`, `lerp(a, b, t)`, `quadPt(p0, p1, p2, t)`
- `applyCamera(ctx, focus: CGPoint, zoom: CGFloat, panX: CGFloat = 0, panY: CGFloat = 0)`

## Charakter (`posesDir` aus `theme.json`, dynamisch gescannt)
- `drawCharacterPose(ctx, pose: "<key>", cx, bottomY, height, globalT, beatT = 1.0, flipX = false)`
- `drawCharacterPoseSequence(ctx, [("standard", 0), ("zeigen", 1.8)], t: t, cx:, bottomY:, height:, globalT:)`
- `drawCharacterCloseup(ctx, pose:, cx:, eyeY:, eyeDist:, globalT:, beatT:, gaze: nil)`
- `drawCharacterPeek(ctx, pose:, edge: "right"|"left"|"bottom", prog: 0…1, along:, eyeDist:, globalT:, beatT:)`
- Optionales `gesicht.json` in `posesDir` aktiviert automatisches Blinzeln + Lip-Sync aus `amp_24fps.bin` (`characterTalks = false` deaktiviert Sprechen).

## Requisiten, Badges & Flaggen
- `drawRegalProp(ctx, name: "<name>", in: rect, flipX: false) { /* optionaler Code-Fallback */ }`
- `drawBadgeLogo(ctx, key: "<key>", in: rect, bg:, border:, pad:)` (lädt PNG aus `logosDir` oder zeigt sauberes Badge-Label)
- `drawFlag(ctx, country: "DE"|"CH"|"FR"|"IT"|"US", rect:) -> CGRect`

## Primitives, Karten & Daten-Bausteine
- `fillRounded(ctx, rect, radius, fill, stroke = nil, lw = 2.0)`
- `drawPaperCard(ctx, rect, radius = 6, fill = paperCream, stroke = paperEdge, lw = 1.6, shadow = 6)`
- `drawText(ctx, text, x, y, size, fontName = fontDisplay, color = inkBlack, centered = false) -> CGFloat`
- `drawRedUnderline(ctx, x0, x1, y, prog, lw = 4.2)` · `drawRedStrike(ctx, x0, x1, y, prog, lw = 2.6)`
- `drawAccentBurst(ctx, x, y, scale, globalT)` · `drawNodeOrbit(ctx, x, y, r)`
- `drawTrimArrow(ctx, from:, to:, prog, color = inkBlack, width = 2.6, dashed = false, bend = 0)`
- `drawRubberStamp(ctx, text, center:, angle = 0.09, prog)`
- `drawStickyNote(ctx, tag, lines:, rect, prog, tilt = -0.025)`
- `drawSkillCard(ctx, label, rect, subLines = [], hasClip = false, prog = 1.0)` · `drawSkillRail(ctx, cards:, x, y, width, prog)`
- `drawTactileFolder(ctx, label, rect, prop: "receipts"|"key"|"exam"|"box"|"papers", prog)`
- `drawFilingCabinet(ctx, title: "MEMORY", rect, labels:, openIdx:, openProg:)`
- `drawCursor(ctx, pos, clickProg = 0)` · `drawComicPanel(ctx, rect, bg:, awning:) { c, inner in ... }`
- `drawSpotlightDim(ctx, focusRect:, prog, dimAlpha = 0.56, borderColor = accentColor)`
- `drawQuoteHighlightCard(ctx, lines:, highlightIdx:, source:, badgeKey:, rect:, prog:, hlProg:)`
- `drawThreeBucketBoard(ctx, buckets: [(title, sub, tags, color)], rect:, prog:)`
- `drawBlindRevealTable(ctx, headers:, rows: [(badge, label, cells)], hiddenPrefix: "PUNKT", rect:, numProg:, logoProg:)`
- `drawVerdictDossier(ctx, tag:, title:, badgeKey:, pillars: [(label, note, score, color)], verdict:, rect:, prog:, stampProg:)`
- `drawPunchlineStat(ctx, bigValue:, label:, sub:, accent:, prog:)`
- `drawLineChart(ctx, title:, points: [(label, value)], rect:, prog:, unitPrefix:, unitSuffix:, lineCol:, sourceText:)`
- `drawQuadrantBoard(ctx, title:, xLow:, xHigh:, yLow:, yHigh:, items: [(label, badge, x, y, highlight)], rect:, prog:)`
- `drawHighlighter(ctx, rect, prog, color = yellowSticky, alpha = 0.62)`
- `drawAnimatedCounter(ctx, from:, to:, prefix:, suffix:, decimals:, prog:, x:, y:, size:, fontName:, color:, centered:)`
- `wordBeat(globalT, at:, dur:)` · `drawWordPopBadge(ctx, text:, center:, globalT:, cue:, fill:, textColor:, size:)`
- `printLayer(ctx) { /* Props / Hintergründe mit feinem Druck-Korn */ }`
