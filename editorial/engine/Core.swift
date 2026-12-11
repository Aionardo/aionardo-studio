import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

// =========================================================================
// EDITORIAL CORE ENGINE — THEME-DRIVEN PRIMITIVES & CHARACTER RIG
// Portable, explicit sRGB, pre-cached backgrounds, zero hardcoded brand lock.
// Reads `EDITORIAL_THEME` -> `<root>/brand/theme.json` -> `<root>/themes/demo/theme.json`.
// =========================================================================

let W = Int(ProcessInfo.processInfo.environment["EDITORIAL_W"] ?? "") ?? 1280
let H = Int(ProcessInfo.processInfo.environment["EDITORIAL_H"] ?? "") ?? 720
let isVertical = H > W
let fps = 24
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!

struct Chapter {
    let start: Double
    let end: Double
    let title: String
    let transitionOut: String // "whip_left" | "pan_up" | "zoom_portal" | "zoom_out"
}

struct StampEvent {
    let time: Double
    let vol: Double
}

let envMap = ProcessInfo.processInfo.environment
let projectRoot: String = {
    if let p = envMap["EDITORIAL_PROJECT_ROOT"], !p.isEmpty { return p }
    return FileManager.default.currentDirectoryPath
}()

func resolveProjectPath(_ raw: String) -> String {
    if raw.hasPrefix("/") { return raw }
    return "\(projectRoot)/\(raw)"
}

let themeJSON: [String: Any] = {
    let candidates = [
        envMap["EDITORIAL_THEME"],
        "\(projectRoot)/brand/theme.json",
        "\(projectRoot)/themes/demo/theme.json"
    ].compactMap { $0 }
    for path in candidates where !path.isEmpty {
        if let d = FileManager.default.contents(atPath: path),
           let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] {
            return j
        }
    }
    return [:]
}()

func col(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1.0) -> CGColor {
    CGColor(colorSpace: srgb, components: [r / 255.0, g / 255.0, b / 255.0, a])!
}

func hexColor(_ hex: String, alpha: CGFloat = 1.0) -> CGColor? {
    var h = hex.trimmingCharacters(in: .whitespacesAndNewlines)
    if h.hasPrefix("#") { h.removeFirst() }
    guard h.count == 6, let v = UInt32(h, radix: 16) else { return nil }
    return col(CGFloat((v >> 16) & 255), CGFloat((v >> 8) & 255), CGFloat(v & 255), alpha)
}

func envColor(_ k: String) -> CGColor? {
    guard let h = envMap[k], !h.isEmpty else { return nil }
    return hexColor(h)
}

func themeColor(_ key: String, fallback: CGColor) -> CGColor {
    if let pal = themeJSON["palette"] as? [String: Any], let hx = pal[key] as? String, let c = hexColor(hx) {
        return c
    }
    return fallback
}

func themeFont(_ key: String, fallback: String) -> String {
    if let fonts = themeJSON["fonts"] as? [String: Any], let name = fonts[key] as? String, !name.isEmpty {
        return name
    }
    return fallback
}

func themeBool(_ section: String, _ key: String, fallback: Bool) -> Bool {
    if let sec = themeJSON[section] as? [String: Any], let b = sec[key] as? Bool { return b }
    return fallback
}

func themePath(_ section: String, _ key: String, envKey: String, fallback: String) -> String {
    if let ev = envMap[envKey], !ev.isEmpty { return ev }
    if let sec = themeJSON[section] as? [String: Any], let raw = sec[key] as? String, !raw.isEmpty {
        return resolveProjectPath(raw)
    }
    return resolveProjectPath(fallback)
}

let posesDir       = themePath("character", "posesDir", envKey: "EDITORIAL_POSES_DIR", fallback: "themes/demo/posen")
let regalDir       = themePath("paths", "regalDir", envKey: "EDITORIAL_REGAL_DIR", fallback: "themes/demo/props")
let propsDir       = themePath("paths", "propsDir", envKey: "EDITORIAL_PROPS_DIR", fallback: "editorial/assets/props")
let logosDir       = themePath("paths", "logosDir", envKey: "EDITORIAL_LOGOS_DIR", fallback: "themes/demo/logos")
let sfxDir         = themePath("paths", "sfxDir", envKey: "EDITORIAL_SFX_DIR", fallback: "brand/sfx")
let actionsDir     = themePath("paths", "actionsDir", envKey: "EDITORIAL_ACTIONS_DIR", fallback: "editorial/assets/handlungen")
let actionsFreeDir = themePath("paths", "actionsFreeDir", envKey: "EDITORIAL_ACTIONS_FREE_DIR", fallback: "editorial/assets/handlungen_frei")

// =========================================================================
// THEME PALETTE (neutral demo defaults; overridden by brand/theme.json)
// =========================================================================
let bgBase       = themeColor("bgBase", fallback: col(234, 230, 223))
let bgLight      = themeColor("bgLight", fallback: col(245, 242, 236))
let bgDark       = themeColor("bgDark", fallback: col(213, 207, 196))
let kraftBg      = bgBase
let kraftLight   = bgLight
let kraftDark    = bgDark
let paperCream   = themeColor("paper", fallback: col(255, 255, 255))
let paperEdge    = themeColor("paperEdge", fallback: col(200, 193, 180))
let paperShadow  = col(40, 34, 28, 0.20)
let inkBlack     = themeColor("ink", fallback: col(28, 27, 25))
let inkMuted     = themeColor("inkMuted", fallback: col(107, 101, 93))
let redMarker    = themeColor("marker", fallback: col(201, 74, 56))
let accentColor  = envColor("EDITORIAL_ACCENT") ?? themeColor("accent", fallback: col(46, 111, 149))
let coralAccent  = accentColor
let terracottaBg = themeColor("bgDark", fallback: col(190, 118, 92))
let yellowSticky = themeColor("highlight", fallback: col(232, 185, 72))
let yellowTile   = yellowSticky
let pinkAlert    = themeColor("alert", fallback: col(217, 122, 102))
let greenOk      = themeColor("ok", fallback: col(78, 122, 88))
let termBg       = themeColor("terminalBg", fallback: col(23, 22, 20))
let termHeader   = themeColor("terminalHeader", fallback: col(42, 40, 36))
let espressoBg   = themeColor("darkBg", fallback: col(31, 29, 26))
let charAccent   = themeColor("characterAccent", fallback: accentColor)
let charBlue     = charAccent
let woodWarm     = col(168, 108, 66)
let woodDark     = col(110, 68, 42)
let nightSky     = col(34, 30, 36)

let fontDisplay     = themeFont("display", fallback: "Georgia-Bold")
let fontItalic      = themeFont("italic", fallback: "Georgia-Italic")
let fontHeading     = themeFont("heading", fallback: "HelveticaNeue-Bold")
let fontMono        = themeFont("mono", fallback: "Menlo-Bold")
let fontMonoRegular = themeFont("monoRegular", fallback: "Menlo-Regular")
let fontImpact      = themeFont("impact", fallback: "Impact")

// =========================================================================
// MATH & EASING
// =========================================================================
@inline(__always) func clamp01(_ x: Double) -> Double { max(0.0, min(1.0, x)) }
@inline(__always) func easeOut(_ x: Double) -> Double { let t = clamp01(x); return 1.0 - pow(1.0 - t, 3.0) }
@inline(__always) func easeIn(_ x: Double) -> Double { let t = clamp01(x); return t * t }
@inline(__always) func easeInOut(_ x: Double) -> Double { let t = clamp01(x); return t < 0.5 ? 4 * t * t * t : 1 - pow(-2 * t + 2, 3) / 2 }
@inline(__always) func easeBack(_ x: Double) -> Double {
    let t = clamp01(x); let c1 = 1.70158, c3 = c1 + 1.0
    return 1.0 + c3 * pow(t - 1.0, 3.0) + c1 * pow(t - 1.0, 2.0)
}
@inline(__always) func lerp(_ a: CGFloat, _ b: CGFloat, _ t: CGFloat) -> CGFloat { a + (b - a) * t }
@inline(__always) func lerp(_ a: CGFloat, _ b: CGFloat, _ t: Double) -> CGFloat { a + (b - a) * CGFloat(t) }
@inline(__always) func quadPt(_ p0: CGPoint, _ p1: CGPoint, _ p2: CGPoint, _ t: Double) -> CGPoint {
    let u = CGFloat(1.0 - t), tt = CGFloat(t)
    return CGPoint(x: u * u * p0.x + 2 * u * tt * p1.x + tt * tt * p2.x, y: u * u * p0.y + 2 * u * tt * p1.y + tt * tt * p2.y)
}
@inline(__always) func quadTan(_ p0: CGPoint, _ p1: CGPoint, _ p2: CGPoint, _ t: Double) -> CGPoint {
    let u = CGFloat(1.0 - t), tt = CGFloat(t)
    return CGPoint(x: 2 * u * (p1.x - p0.x) + 2 * tt * (p2.x - p1.x), y: 2 * u * (p1.y - p0.y) + 2 * tt * (p2.y - p1.y))
}

// =========================================================================
// ASSET LOADING (REGAL PROPS, LOGOS, ACTION CLIPS)
// =========================================================================
func loadOptionalPNG(_ path: String) -> CGImage? {
    guard FileManager.default.fileExists(atPath: path),
          let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        return nil
    }
    return img
}

func loadPNG(_ path: String) -> CGImage {
    guard let img = loadOptionalPNG(path) else {
        fatalError("Missing PNG asset: \(path)")
    }
    return img
}

var propImageCache: [String: CGImage?] = [:]
func loadRegalProp(_ name: String) -> CGImage? {
    if let cached = propImageCache[name] { return cached }
    let candidates = [
        "\(regalDir)/\(name).png",
        "\(propsDir)/\(name).png",
        "\(regalDir)/\(name)",
        "\(propsDir)/\(name)"
    ]
    for path in candidates {
        if let img = loadOptionalPNG(path) {
            propImageCache[name] = img
            return img
        }
    }
    propImageCache[name] = nil
    return nil
}

@discardableResult
func drawRegalProp(_ ctx: CGContext, name: String, in rect: CGRect, flipX: Bool = false, fallback: (() -> Void)? = nil) -> Bool {
    guard let img = loadRegalProp(name) else {
        fallback?()
        return false
    }
    let iw = CGFloat(img.width), ih = CGFloat(img.height)
    let sc = min(rect.width / max(1, iw), rect.height / max(1, ih))
    let dw = iw * sc, dh = ih * sc
    let dr = CGRect(x: rect.midX - dw / 2, y: rect.midY - dh / 2, width: dw, height: dh)
    ctx.saveGState()
    if flipX {
        ctx.translateBy(x: rect.midX, y: 0); ctx.scaleBy(x: -1, y: 1); ctx.translateBy(x: -rect.midX, y: 0)
    }
    ctx.draw(img, in: dr)
    ctx.restoreGState()
    return true
}

struct ActionClipMeta { let frames: Int; let fps: Double; let aspect: CGFloat; let bg: CGColor }
var actionMetaCache: [String: ActionClipMeta] = [:]
func actionClipMeta(_ name: String) -> ActionClipMeta? {
    if let m = actionMetaCache[name] { return m }
    guard let d = FileManager.default.contents(atPath: "\(actionsDir)/handlungen.json"),
          let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
          let e = j[name] as? [String: Any], let n = e["frames"] as? Int else { return nil }
    let w = CGFloat((e["w"] as? Int) ?? 1280), h = CGFloat((e["h"] as? Int) ?? 720)
    let bg = (e["bg"] as? String).flatMap { hexColor($0) } ?? col(14, 14, 15)
    let m = ActionClipMeta(frames: n, fps: (e["fps"] as? Double) ?? Double((e["fps"] as? Int) ?? 25), aspect: w / h, bg: bg)
    actionMetaCache[name] = m
    return m
}

func actionClipDuration(_ name: String) -> Double {
    guard let m = actionClipMeta(name) else { return 0 }
    return Double(m.frames) / m.fps
}
func actionClipAspect(_ name: String) -> CGFloat { actionClipMeta(name)?.aspect ?? 16.0 / 9.0 }

func drawActionClip(_ ctx: CGContext, name: String, t: Double, in rect: CGRect? = nil,
                    speed: Double = 1.0, mode: String = "hold", flipX: Bool = false, fit: String = "auto") {
    guard let m = actionClipMeta(name), m.frames > 0 else { return }
    let n = m.frames
    var i = Int(floor(max(0, t) * m.fps * speed))
    switch mode {
    case "loop": i = i % n
    case "pingpong": let p = i % max(1, 2 * n - 2); i = p < n ? p : 2 * n - 2 - p
    default: i = min(i, n - 1)
    }
    let path = String(format: "%@/%@/%04d.jpg", actionsDir, name, i)
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { return }
    let r = rect ?? CGRect(x: 0, y: 0, width: CGFloat(W), height: CGFloat(H))
    let iw = CGFloat(img.width), ih = CGFloat(img.height)
    let mismatch = abs((iw / ih) - (r.width / r.height)) / (r.width / r.height)
    let contain = fit == "fit" || (fit == "auto" && mismatch > 0.12)
    let sc = contain ? min(r.width / iw, r.height / ih) : max(r.width / iw, r.height / ih)
    let dw = iw * sc, dh = ih * sc
    ctx.saveGState()
    ctx.clip(to: r)
    if contain { ctx.setFillColor(m.bg); ctx.fill(r) }
    if flipX { ctx.translateBy(x: r.midX, y: 0); ctx.scaleBy(x: -1, y: 1); ctx.translateBy(x: -r.midX, y: 0) }
    ctx.interpolationQuality = .high
    let y = contain ? r.midY - dh / 2 : r.maxY - dh
    ctx.draw(img, in: CGRect(x: r.midX - dw / 2, y: y, width: dw, height: dh))
    ctx.restoreGState()
}

func drawActionClipWindow(_ ctx: CGContext, name: String, t: Double, rect: CGRect, style: String = "karte",
                          mode: String = "hold", speed: Double = 1.0, flipX: Bool = false, tilt: CGFloat = 0, prog: Double = 1.0) {
    let p = CGFloat(clamp01(prog))
    guard p > 0 else { return }
    ctx.saveGState()
    ctx.setAlpha(p)
    if tilt != 0 { ctx.translateBy(x: rect.midX, y: rect.midY); ctx.rotate(by: tilt); ctx.translateBy(x: -rect.midX, y: -rect.midY) }
    let isMon = style == "monitor"
    let pad: CGFloat = isMon ? max(10, rect.width * 0.022) : max(9, rect.width * 0.02)
    let outer = rect.insetBy(dx: -pad, dy: -pad)
    if isMon {
        let neckW = rect.width * 0.09, footW = rect.width * 0.34, baseY = rect.minY - rect.height * 0.16
        fillRounded(ctx, CGRect(x: rect.midX - neckW / 2, y: baseY + 6, width: neckW, height: outer.minY - baseY), radius: 4, fill: termHeader)
        fillRounded(ctx, CGRect(x: rect.midX - footW / 2, y: baseY, width: footW, height: 10), radius: 5, fill: inkBlack)
    }
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -8), blur: 18, color: paperShadow)
    fillRounded(ctx, outer, radius: isMon ? 18 : 10, fill: isMon ? inkBlack : paperCream, stroke: isMon ? nil : paperEdge, lw: 2)
    ctx.restoreGState()
    ctx.saveGState()
    let inner = CGPath(roundedRect: rect, cornerWidth: isMon ? 8 : 4, cornerHeight: isMon ? 8 : 4, transform: nil)
    ctx.addPath(inner); ctx.clip()
    ctx.setFillColor(actionClipMeta(name)?.bg ?? col(14, 14, 15)); ctx.fill(rect)
    drawActionClip(ctx, name: name, t: t, in: rect, speed: speed, mode: mode, flipX: flipX)
    ctx.restoreGState()
    ctx.restoreGState()
}

struct ActionCutoutMeta { let frames: Int; let fps: Double; let w: CGFloat; let h: CGFloat; let eye: CGFloat; let groundY: CGFloat; let anchorX: CGFloat; let bodyH: CGFloat }
var actionCutoutCache: [String: ActionCutoutMeta] = [:]
func actionCutoutMeta(_ name: String) -> ActionCutoutMeta? {
    if let m = actionCutoutCache[name] { return m }
    guard let d = FileManager.default.contents(atPath: "\(actionsFreeDir)/frei.json"),
          let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
          let e = j[name] as? [String: Any], let n = e["frames"] as? Int else { return nil }
    func f(_ k: String, _ dflt: Double) -> CGFloat { CGFloat((e[k] as? Double) ?? Double((e[k] as? Int) ?? Int(dflt))) }
    let m = ActionCutoutMeta(frames: n, fps: Double(f("fps", 25)), w: f("w", 1), h: f("h", 1), eye: f("eyeDist", 100),
                             groundY: f("groundY", 0), anchorX: f("anchorX", 0), bodyH: f("bodyH", 0))
    actionCutoutCache[name] = m
    return m
}

func poseEyePerHeight() -> CGFloat {
    let refKey = loadFullPose("standard") != nil ? "standard" : "hueften"
    if let ref = loadFullPose(refKey) {
        let rm = poseMetrics(refKey, ref)
        if rm.eyeD > 0.005 && rm.body > 0.1 { return rm.eyeD / rm.body }
    }
    return 0.15
}

func drawActionCutout(_ ctx: CGContext, name: String, t: Double, cx: CGFloat, bottomY: CGFloat, height: CGFloat,
                      speed: Double = 1.0, mode: String = "hold", flipX: Bool = false) {
    guard let m = actionCutoutMeta(name), m.frames > 0 else { return }
    let n = m.frames
    var i = Int(floor(max(0, t) * m.fps * speed))
    switch mode {
    case "loop": i = i % n
    case "pingpong": let p = i % max(1, 2 * n - 2); i = p < n ? p : 2 * n - 2 - p
    default: i = min(i, n - 1)
    }
    let path = String(format: "%@/%@/%04d.png", actionsFreeDir, name, i)
    guard let img = loadOptionalPNG(path) else { return }
    let s = m.bodyH > 1 ? height / m.bodyH : height * poseEyePerHeight() / m.eye
    let dw = m.w * s, dh = m.h * s
    let x0 = cx - m.anchorX * s, y0 = bottomY - (m.h - m.groundY) * s
    ctx.saveGState()
    if flipX { ctx.translateBy(x: cx, y: 0); ctx.scaleBy(x: -1, y: 1); ctx.translateBy(x: -cx, y: 0) }
    ctx.interpolationQuality = .high
    ctx.draw(img, in: CGRect(x: x0, y: y0, width: dw, height: dh))
    ctx.restoreGState()
}

// =========================================================================
// CACHED BACKGROUNDS (DERIVED FROM THEME PALETTE)
// =========================================================================
func buildCachedBG(mode: Int) -> CGImage {
    let ctx = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let wf = CGFloat(W), hf = CGFloat(H)
    let cx = wf * 0.5, cy = hf * 0.5
    let maxR = hypot(cx, cy) * 1.12
    if mode == 2 {
        let g = CGGradient(colorsSpace: srgb, colors: [terracottaBg, bgDark, espressoBg] as CFArray, locations: [0, 0.55, 1])!
        ctx.drawRadialGradient(g, startCenter: CGPoint(x: cx, y: cy + hf * 0.028), startRadius: 60, endCenter: CGPoint(x: cx, y: cy), endRadius: maxR, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
    } else if mode == 3 {
        let g = CGGradient(colorsSpace: srgb, colors: [termHeader, espressoBg, termBg] as CFArray, locations: [0, 0.6, 1])!
        ctx.drawRadialGradient(g, startCenter: CGPoint(x: cx, y: cy), startRadius: 60, endCenter: CGPoint(x: cx, y: cy), endRadius: maxR, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
    } else if mode == 4 {
        ctx.setFillColor(bgBase); ctx.fill(CGRect(x: 0, y: 0, width: wf, height: hf))
    } else {
        let g = CGGradient(colorsSpace: srgb, colors: [bgLight, bgBase, bgDark] as CFArray, locations: [0, 0.58, 1])!
        ctx.drawRadialGradient(g, startCenter: CGPoint(x: wf * 0.4375, y: cy + hf * 0.028), startRadius: 80, endCenter: CGPoint(x: cx, y: cy), endRadius: maxR, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
        if mode == 1 {
            let hx = isVertical ? cx : wf * (510.0 / 1280.0)
            let hy = cy
            let rx = wf * (isVertical ? 0.44 : 465.0 / 1280.0)
            let ry = hf * (isVertical ? 0.34 : 275.0 / 720.0)
            ctx.setFillColor(bgLight.copy(alpha: 0.42)!)
            ctx.fillEllipse(in: CGRect(x: hx - rx, y: hy - ry, width: rx * 2, height: ry * 2))
        }
    }
    var s: UInt64 = 1337
    for _ in 0..<650 {
        s = s &* 6364136223846793005 &+ 1442695040888963407
        let x = CGFloat(Double((s >> 33) & 0xFFFFFF) / Double(0x1000000) * Double(W))
        s = s &* 6364136223846793005 &+ 1442695040888963407
        let y = CGFloat(Double((s >> 33) & 0xFFFFFF) / Double(0x1000000) * Double(H))
        s = s &* 6364136223846793005 &+ 1442695040888963407
        let light = ((s >> 40) & 1) == 1
        let sz: CGFloat = 1.2 + CGFloat((s >> 42) & 3) * 0.35
        ctx.setFillColor(light ? col(255, 255, 255, 0.12) : col(40, 32, 24, 0.06))
        ctx.fill(CGRect(x: x, y: y, width: sz, height: sz))
    }
    if mode != 4 {
        let vig = CGGradient(colorsSpace: srgb, colors: [col(0, 0, 0, 0), col(20, 16, 12, 0.14)] as CFArray, locations: [0.68, 1.0])!
        ctx.drawRadialGradient(vig, startCenter: CGPoint(x: cx, y: cy), startRadius: min(cx, cy) * 0.83, endCenter: CGPoint(x: cx, y: cy), endRadius: maxR, options: [.drawsAfterEndLocation])
    }
    return ctx.makeImage()!
}

let bgPlain      = buildCachedBG(mode: 0)
let bgFlat       = buildCachedBG(mode: 4)
let bgHalo       = buildCachedBG(mode: 1)
let bgTerracotta = bgHalo
let bgEspresso   = buildCachedBG(mode: 3)

// =========================================================================
// DRAWING PRIMITIVES
// =========================================================================
var fontCache: [String: CTFont] = [:]
func getFont(_ name: String, _ size: CGFloat) -> CTFont {
    let key = "\(name)_\(Int(size * 10))"
    if let f = fontCache[key] { return f }
    let f = CTFontCreateWithName(name as CFString, size, nil)
    fontCache[key] = f
    return f
}

func fillRounded(_ ctx: CGContext, _ r: CGRect, radius: CGFloat, fill: CGColor?, stroke: CGColor? = nil, lw: CGFloat = 2.0) {
    let path = CGPath(roundedRect: r, cornerWidth: radius, cornerHeight: radius, transform: nil)
    if let f = fill { ctx.addPath(path); ctx.setFillColor(f); ctx.fillPath() }
    if let s = stroke { ctx.addPath(path); ctx.setStrokeColor(s); ctx.setLineWidth(lw); ctx.strokePath() }
}

func drawPaperCard(_ ctx: CGContext, _ r: CGRect, radius: CGFloat = 6, fill: CGColor = paperCream, stroke: CGColor = paperEdge, lw: CGFloat = 1.6, shadow: CGFloat = 6) {
    fillRounded(ctx, r.offsetBy(dx: shadow * 0.65, dy: -shadow), radius: radius, fill: paperShadow)
    fillRounded(ctx, r, radius: radius, fill: fill, stroke: stroke, lw: lw)
}

@discardableResult
func drawText(_ ctx: CGContext, _ text: String, x: CGFloat, y: CGFloat, size: CGFloat, fontName: String = fontDisplay, color: CGColor = inkBlack, centered: Bool = false) -> CGFloat {
    let font = getFont(fontName, size)
    let attr = CFAttributedStringCreate(nil, text as CFString, [
        kCTFontAttributeName: font,
        kCTForegroundColorAttributeName: color
    ] as CFDictionary)!
    let line = CTLineCreateWithAttributedString(attr)
    let w = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil))
    ctx.saveGState()
    ctx.textMatrix = .identity
    ctx.textPosition = CGPoint(x: centered ? (x - w / 2) : x, y: y)
    CTLineDraw(line, ctx)
    ctx.restoreGState()
    return w
}

func drawRedUnderline(_ ctx: CGContext, x0: CGFloat, x1: CGFloat, y: CGFloat, prog: Double, lw: CGFloat = 4.2) {
    let p = easeOut(prog)
    if p <= 0.005 { return }
    let ex = lerp(x0, x1, p)
    ctx.saveGState()
    ctx.setStrokeColor(redMarker); ctx.setLineWidth(lw); ctx.setLineCap(.round)
    ctx.move(to: CGPoint(x: x0, y: y))
    ctx.addQuadCurve(to: CGPoint(x: ex, y: y + 2), control: CGPoint(x: (x0 + ex) / 2, y: y - 3))
    ctx.strokePath()
    if p > 0.35 {
        let p2 = easeOut((p - 0.35) / 0.65)
        ctx.setLineWidth(lw * 0.55)
        ctx.move(to: CGPoint(x: x0 + 6, y: y - 7))
        ctx.addLine(to: CGPoint(x: lerp(x0 + 6, x1 - 4, p2), y: y - 6))
        ctx.strokePath()
    }
    ctx.restoreGState()
}

func drawRedStrike(_ ctx: CGContext, x0: CGFloat, x1: CGFloat, y: CGFloat, prog: Double, lw: CGFloat = 2.6) {
    let p = easeOut(prog)
    if p <= 0.01 { return }
    ctx.saveGState()
    ctx.setStrokeColor(redMarker); ctx.setLineWidth(lw); ctx.setLineCap(.round)
    ctx.move(to: CGPoint(x: x0, y: y - 1))
    ctx.addLine(to: CGPoint(x: lerp(x0, x1, p), y: y + 1.5))
    ctx.strokePath()
    ctx.restoreGState()
}

func drawAccentBurst(_ ctx: CGContext, x: CGFloat, y: CGFloat, scale: CGFloat, globalT: Double, color: CGColor = accentColor) {
    if scale <= 0.01 { return }
    ctx.saveGState()
    ctx.translateBy(x: x, y: y)
    ctx.scaleBy(x: scale, y: scale)
    ctx.rotate(by: CGFloat(sin(globalT * 1.1) * 0.08))
    ctx.setStrokeColor(color); ctx.setLineWidth(6.2); ctx.setLineCap(.round)
    for i in 0..<10 {
        let ang = CGFloat(i) * (.pi * 2.0 / 10.0)
        let r1: CGFloat = 7.0, r2: CGFloat = (i % 2 == 0) ? 24.0 : 19.0
        ctx.move(to: CGPoint(x: cos(ang) * r1, y: sin(ang) * r1))
        ctx.addLine(to: CGPoint(x: cos(ang) * r2, y: sin(ang) * r2))
    }
    ctx.strokePath()
    ctx.restoreGState()
}

func drawCoralEmblem(_ ctx: CGContext, x: CGFloat, y: CGFloat, scale: CGFloat, globalT: Double) {
    drawAccentBurst(ctx, x: x, y: y, scale: scale, globalT: globalT, color: accentColor)
}

func drawNodeOrbit(_ ctx: CGContext, x: CGFloat, y: CGFloat, r: CGFloat) {
    ctx.saveGState()
    ctx.translateBy(x: x, y: y)
    ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.4)
    for i in 0..<6 {
        let a = CGFloat(i) * (.pi / 3.0)
        let cx = cos(a) * r * 0.38, cy = sin(a) * r * 0.38
        ctx.strokeEllipse(in: CGRect(x: cx - r * 0.42, y: cy - r * 0.42, width: r * 0.84, height: r * 0.84))
    }
    ctx.restoreGState()
}

func drawTrimArrow(_ ctx: CGContext, from p0: CGPoint, to p2: CGPoint, prog: Double, color: CGColor = inkBlack, width: CGFloat = 2.6, dashed: Bool = false, bend: CGFloat = 0) {
    let p = easeOut(prog)
    if p <= 0.01 { return }
    let mid = CGPoint(x: (p0.x + p2.x) / 2, y: (p0.y + p2.y) / 2 + bend)
    ctx.saveGState()
    ctx.setStrokeColor(color); ctx.setLineWidth(width); ctx.setLineCap(.round)
    if dashed { ctx.setLineDash(phase: 0, lengths: [6, 5]) }
    let steps = 22
    let mS = max(1, Int(Double(steps) * p))
    let path = CGMutablePath()
    for k in 0...mS {
        let pt = quadPt(p0, mid, p2, Double(k) / Double(steps))
        if k == 0 { path.move(to: pt) } else { path.addLine(to: pt) }
    }
    ctx.addPath(path); ctx.strokePath()
    if p > 0.82 && !dashed {
        let end = quadPt(p0, mid, p2, p)
        let tan = quadTan(p0, mid, p2, p)
        let ang = atan2(tan.y, tan.x)
        let hs: CGFloat = 10.0
        ctx.setLineDash(phase: 0, lengths: [])
        ctx.move(to: end); ctx.addLine(to: CGPoint(x: end.x - cos(ang - 0.5) * hs, y: end.y - sin(ang - 0.5) * hs))
        ctx.move(to: end); ctx.addLine(to: CGPoint(x: end.x - cos(ang + 0.5) * hs, y: end.y - sin(ang + 0.5) * hs))
        ctx.strokePath()
    }
    ctx.restoreGState()
}

// =========================================================================
// REUSABLE EDITORIAL PROPS
// =========================================================================
func drawRubberStamp(_ ctx: CGContext, text: String, center: CGPoint, angle: CGFloat = 0.09, prog: Double) {
    if prog <= 0.0 { return }
    let p = clamp01(prog)
    let sc = CGFloat(lerp(2.4, 1.0, easeOut(p)))
    let alpha = CGFloat(min(1.0, p * 4.0))
    ctx.saveGState()
    ctx.translateBy(x: center.x, y: center.y); ctx.rotate(by: angle); ctx.scaleBy(x: sc, y: sc); ctx.setAlpha(alpha)
    let w: CGFloat = max(150, CGFloat(text.count) * 19.0 + 36), h: CGFloat = 56
    let r = CGRect(x: -w / 2, y: -h / 2, width: w, height: h)
    fillRounded(ctx, r, radius: 5, fill: paperCream.copy(alpha: 0.88), stroke: redMarker, lw: 4.0)
    fillRounded(ctx, r.insetBy(dx: 5, dy: 5), radius: 3, fill: nil, stroke: redMarker, lw: 1.5)
    drawText(ctx, text, x: 0, y: -11, size: 28, fontName: fontImpact, color: redMarker, centered: true)
    ctx.restoreGState()
}

func drawStickyNote(_ ctx: CGContext, tag: String, lines: [String], rect: CGRect, prog: Double, tilt: CGFloat = -0.025) {
    if prog <= 0.0 { return }
    let sc = CGFloat(easeBack(prog))
    ctx.saveGState()
    ctx.translateBy(x: rect.midX, y: rect.midY); ctx.rotate(by: tilt); ctx.scaleBy(x: sc, y: sc)
    let r = CGRect(x: -rect.width / 2, y: -rect.height / 2, width: rect.width, height: rect.height)
    fillRounded(ctx, r.offsetBy(dx: 4, dy: -6), radius: 3, fill: paperShadow)
    fillRounded(ctx, r, radius: 3, fill: yellowSticky, stroke: col(196, 158, 22), lw: 1.4)
    drawText(ctx, tag, x: r.minX + 12, y: r.maxY - 22, size: 11.5, fontName: fontMono, color: col(80, 56, 12))
    for (i, ln) in lines.enumerated() {
        drawText(ctx, ln, x: r.minX + 12, y: r.maxY - 40 - CGFloat(i) * 17, size: 12.5, fontName: fontHeading, color: inkBlack)
    }
    let cx = r.midX + 18, cy = r.maxY
    ctx.setStrokeColor(col(82, 78, 74)); ctx.setLineWidth(2.6); ctx.setLineCap(.round)
    let clip = CGMutablePath()
    clip.addRoundedRect(in: CGRect(x: cx - 7, y: cy - 16, width: 14, height: 28), cornerWidth: 7, cornerHeight: 7)
    ctx.addPath(clip); ctx.strokePath()
    ctx.restoreGState()
}

func drawSkillCard(_ ctx: CGContext, label: String, rect: CGRect, subLines: [String] = [], hasClip: Bool = false, prog: Double = 1.0) {
    if prog <= 0.0 { return }
    let sc = CGFloat(easeBack(prog))
    ctx.saveGState()
    ctx.translateBy(x: rect.midX, y: rect.midY); ctx.scaleBy(x: sc, y: sc)
    let r = CGRect(x: -rect.width / 2, y: -rect.height / 2, width: rect.width, height: rect.height)
    drawPaperCard(ctx, r, radius: 4, fill: paperCream, stroke: paperEdge, lw: 1.5, shadow: 5)
    ctx.setFillColor(yellowSticky); ctx.fill(CGRect(x: r.minX + 1, y: r.maxY - 12, width: r.width - 2, height: 11))
    drawText(ctx, label, x: r.minX + 14, y: r.maxY - 40, size: min(26, r.height * 0.28), fontName: fontMono, color: inkBlack)
    for (i, ln) in subLines.enumerated() {
        drawText(ctx, ln, x: r.minX + 14, y: r.maxY - 62 - CGFloat(i) * 16, size: 11.5, fontName: fontMonoRegular, color: inkMuted)
    }
    if hasClip {
        ctx.setStrokeColor(redMarker); ctx.setLineWidth(2.4)
        let cp = CGMutablePath(); cp.addRoundedRect(in: CGRect(x: r.maxX - 30, y: r.maxY - 14, width: 12, height: 26), cornerWidth: 6, cornerHeight: 6)
        ctx.addPath(cp); ctx.strokePath()
    }
    ctx.restoreGState()
}

func drawTactileFolder(_ ctx: CGContext, label: String, rect: CGRect, prop: String, prog: Double) {
    if prog <= 0.0 { return }
    let sc = CGFloat(easeBack(prog))
    ctx.saveGState()
    ctx.translateBy(x: rect.midX, y: rect.midY); ctx.scaleBy(x: sc, y: sc)
    let r = CGRect(x: -rect.width / 2, y: -rect.height / 2, width: rect.width, height: rect.height)
    fillRounded(ctx, CGRect(x: r.minX, y: r.maxY - 6, width: min(124, r.width * 0.54), height: 26), radius: 5, fill: col(172, 152, 126), stroke: inkBlack, lw: 1.8)
    fillRounded(ctx, r, radius: 4, fill: col(190, 170, 144), stroke: inkBlack, lw: 1.8)
    drawText(ctx, label, x: r.minX + 10, y: r.maxY + 4, size: 12.0, fontName: fontHeading, color: inkBlack)

    let px = r.midX, py = r.midY + 6
    if prop == "receipts" {
        let doc = CGRect(x: px - 36, y: py - 24, width: 72, height: 82)
        drawPaperCard(ctx, doc, radius: 2, fill: paperCream, stroke: inkBlack, lw: 1.8, shadow: 3)
        for i in 0..<6 {
            ctx.setFillColor(i == 0 ? inkBlack : inkMuted)
            ctx.fill(CGRect(x: doc.minX + 10, y: doc.maxY - 16 - CGFloat(i) * 11, width: i == 0 ? 44 : 52, height: i == 0 ? 4 : 2.5))
        }
    } else if prop == "key" {
        ctx.saveGState()
        ctx.setFillColor(col(238, 198, 48)); ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.2)
        ctx.fillEllipse(in: CGRect(x: px - 24, y: py + 14, width: 32, height: 32)); ctx.strokeEllipse(in: CGRect(x: px - 24, y: py + 14, width: 32, height: 32))
        ctx.setFillColor(bgBase); ctx.fillEllipse(in: CGRect(x: px - 14, y: py + 24, width: 12, height: 12)); ctx.strokeEllipse(in: CGRect(x: px - 14, y: py + 24, width: 12, height: 12))
        fillRounded(ctx, CGRect(x: px - 12, y: py - 30, width: 9, height: 46), radius: 2, fill: col(238, 198, 48), stroke: inkBlack, lw: 2.0)
        fillRounded(ctx, CGRect(x: px - 3, y: py - 22, width: 11, height: 6), radius: 1, fill: col(238, 198, 48), stroke: inkBlack, lw: 1.6)
        fillRounded(ctx, CGRect(x: px - 3, y: py - 12, width: 8, height: 6), radius: 1, fill: col(238, 198, 48), stroke: inkBlack, lw: 1.6)
        ctx.translateBy(x: px + 18, y: py + 14); ctx.rotate(by: -0.25)
        fillRounded(ctx, CGRect(x: -10, y: -34, width: 24, height: 40), radius: 3, fill: paperCream, stroke: inkBlack, lw: 1.6)
        ctx.restoreGState()
    } else if prop == "exam" {
        let doc = CGRect(x: px - 36, y: py - 22, width: 72, height: 84)
        drawPaperCard(ctx, doc, radius: 2, fill: paperCream, stroke: inkBlack, lw: 1.8, shadow: 3)
        for i in 0..<5 {
            let ly = doc.maxY - 18 - CGFloat(i) * 13
            ctx.setFillColor(inkBlack); ctx.fill(CGRect(x: doc.minX + 10, y: ly, width: 38, height: 2.8))
            drawText(ctx, (i == 1 || i == 3) ? "✗" : "✓", x: doc.maxX - 18, y: ly - 3, size: 12, fontName: fontHeading, color: (i == 1 || i == 3) ? redMarker : greenOk)
        }
        ctx.setStrokeColor(redMarker); ctx.setLineWidth(2.0); ctx.strokeEllipse(in: CGRect(x: doc.minX + 6, y: doc.minY + 14, width: 48, height: 22))
    } else if prop == "box" {
        let bx = px - 36, by = py - 22, bw: CGFloat = 54, bh: CGFloat = 52
        fillRounded(ctx, CGRect(x: bx, y: by, width: bw, height: bh), radius: 2, fill: col(206, 152, 92), stroke: inkBlack, lw: 2.0)
        let side = CGMutablePath(); side.move(to: CGPoint(x: bx + bw, y: by)); side.addLine(to: CGPoint(x: bx + bw + 20, y: by + 12)); side.addLine(to: CGPoint(x: bx + bw + 20, y: by + bh + 12)); side.addLine(to: CGPoint(x: bx + bw, y: by + bh)); side.closeSubpath()
        ctx.addPath(side); ctx.setFillColor(col(172, 120, 68)); ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.0); ctx.drawPath(using: .fillStroke)
        let top = CGMutablePath(); top.move(to: CGPoint(x: bx, y: by + bh)); top.addLine(to: CGPoint(x: bx + 20, y: by + bh + 12)); top.addLine(to: CGPoint(x: bx + bw + 20, y: by + bh + 12)); top.addLine(to: CGPoint(x: bx + bw, y: by + bh)); top.closeSubpath()
        ctx.addPath(top); ctx.setFillColor(col(224, 174, 114)); ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.0); ctx.drawPath(using: .fillStroke)
    } else {
        fillRounded(ctx, CGRect(x: r.minX + 12, y: r.minY + 20, width: r.width - 24, height: r.height - 32), radius: 2, fill: paperCream, stroke: inkMuted, lw: 1.2)
    }
    fillRounded(ctx, CGRect(x: r.minX, y: r.minY, width: r.width, height: r.height * 0.34), radius: 3, fill: col(182, 160, 132), stroke: inkBlack, lw: 1.8)
    ctx.restoreGState()
}

func drawSkillRail(_ ctx: CGContext, cards: [String], x: CGFloat, y: CGFloat, width: CGFloat, prog: Double) {
    let p = easeOut(prog)
    if p <= 0.01 { return }
    ctx.setFillColor(inkBlack)
    ctx.fill(CGRect(x: x, y: y, width: width * CGFloat(p), height: 7))
    ctx.fill(CGRect(x: x + 22, y: y + 18, width: (width - 44) * CGFloat(p), height: 5))
    let cw: CGFloat = min(136, (width - 60) / 4.0)
    for (i, lbl) in cards.enumerated() {
        let cp = clamp01((prog - 0.15 - Double(i) * 0.12) / 0.35)
        if cp <= 0 { continue }
        drawSkillCard(ctx, label: lbl, rect: CGRect(x: x + 30 + CGFloat(i) * (cw + 16), y: y + 12, width: cw, height: 56), hasClip: i == cards.count - 1, prog: cp)
    }
}

func drawFilingCabinet(_ ctx: CGContext, title: String = "MEMORY", rect: CGRect, labels: [String], openIdx: Int, openProg: Double) {
    drawPaperCard(ctx, rect, radius: 5, fill: paperCream, stroke: inkBlack, lw: 2.4, shadow: 7)
    drawText(ctx, title, x: rect.midX, y: rect.maxY - 26, size: 17, fontName: fontDisplay, color: inkBlack, centered: true)
    let dh = (rect.height - 54) / CGFloat(max(1, labels.count))
    for (i, lbl) in labels.enumerated() {
        let dy = rect.maxY - 40 - CGFloat(i + 1) * dh
        let isOpen = (i == openIdx)
        let pull = isOpen ? CGFloat(easeOut(openProg) * 14.0) : 0
        let dr = CGRect(x: rect.minX + 12 - pull * 0.3, y: dy + 6 - pull * 0.5, width: rect.width - 24 + pull * 0.6, height: dh - 12)
        fillRounded(ctx, dr, radius: 3, fill: isOpen ? bgLight : bgDark.copy(alpha: 0.45), stroke: inkBlack, lw: 2.0)
        fillRounded(ctx, CGRect(x: dr.midX - 44, y: dr.midY + 4, width: 88, height: 22), radius: 2, fill: paperCream, stroke: inkBlack, lw: 1.4)
        drawText(ctx, lbl, x: dr.midX, y: dr.midY + 9, size: 12.5, fontName: fontHeading, color: inkBlack, centered: true)
        ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.6); ctx.setLineCap(.round)
        ctx.move(to: CGPoint(x: dr.midX - 16, y: dr.minY + 14)); ctx.addQuadCurve(to: CGPoint(x: dr.midX + 16, y: dr.minY + 14), control: CGPoint(x: dr.midX, y: dr.minY + 6)); ctx.strokePath()
    }
}

func drawCursor(_ ctx: CGContext, pos: CGPoint, clickProg: Double = 0) {
    ctx.saveGState()
    if clickProg > 0 && clickProg < 1 {
        let r = CGFloat(6 + clickProg * 26)
        ctx.setStrokeColor(redMarker.copy(alpha: CGFloat(1.0 - clickProg))!); ctx.setLineWidth(2.5)
        ctx.strokeEllipse(in: CGRect(x: pos.x - r, y: pos.y - r, width: r * 2, height: r * 2))
    }
    ctx.translateBy(x: pos.x, y: pos.y)
    let p = CGMutablePath()
    p.move(to: .zero); p.addLine(to: CGPoint(x: 0, y: -24)); p.addLine(to: CGPoint(x: 7, y: -18))
    p.addLine(to: CGPoint(x: 12, y: -27)); p.addLine(to: CGPoint(x: 16, y: -25))
    p.addLine(to: CGPoint(x: 11, y: -16)); p.addLine(to: CGPoint(x: 19, y: -16)); p.closeSubpath()
    ctx.addPath(p); ctx.setFillColor(inkBlack); ctx.setStrokeColor(paperCream); ctx.setLineWidth(2.0); ctx.drawPath(using: .fillStroke)
    ctx.restoreGState()
}

func drawComicPanel(_ ctx: CGContext, rect: CGRect, bg: CGColor = bgLight, awning: Bool = false, content: (CGContext, CGRect) -> Void) {
    drawPaperCard(ctx, rect, radius: 3, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 6)
    let inner = rect.insetBy(dx: 7, dy: 7)
    ctx.saveGState(); ctx.clip(to: inner); ctx.setFillColor(bg); ctx.fill(inner)
    content(ctx, inner)
    if awning {
        ctx.setFillColor(paperCream); ctx.setStrokeColor(inkBlack); ctx.setLineWidth(1.6)
        let n = max(4, Int(inner.width / 58)), sw = inner.width / CGFloat(n)
        for i in 0..<n {
            ctx.fillEllipse(in: CGRect(x: inner.minX + CGFloat(i) * sw, y: inner.maxY - 22, width: sw, height: 34))
            ctx.strokeEllipse(in: CGRect(x: inner.minX + CGFloat(i) * sw, y: inner.maxY - 22, width: sw, height: 34))
        }
    }
    ctx.restoreGState()
    ctx.setStrokeColor(inkBlack); ctx.setLineWidth(1.6); ctx.stroke(inner)
}

// =========================================================================
// CHARACTER POSE RESOLUTION & RENDERING (DYNAMIC DIRECTORY SCAN)
// =========================================================================
var fullPoseCache: [String: CGImage?] = [:]
var poseDirectoryMap: [String: String]? = nil

let poseAliases: [String: String] = {
    guard let d = FileManager.default.contents(atPath: "\(posesDir)/aliases.json"),
          let j = try? JSONSerialization.jsonObject(with: d) as? [String: String] else { return [:] }
    return j
}()

func discoverPoseFiles() -> [String: String] {
    if let m = poseDirectoryMap { return m }
    var map: [String: String] = [:]
    let files = ((try? FileManager.default.contentsOfDirectory(atPath: posesDir)) ?? [])
        .filter { $0.hasSuffix(".png") && !$0.hasSuffix("_raster.png") }
        .sorted()
    for f in files {
        let stem = String(f.dropLast(4))
        map[stem] = f
        // Also support numbered poses like "01_standard.png" -> key "standard"
        if let under = stem.firstIndex(of: "_"),
           stem[..<under].allSatisfy({ $0.isNumber }) {
            let shortKey = String(stem[stem.index(after: under)...])
            if map[shortKey] == nil { map[shortKey] = f }
        }
    }
    poseDirectoryMap = map
    return map
}

func poseFileName(_ key: String) -> String {
    let k = poseAliases[key] ?? key
    let map = discoverPoseFiles()
    return map[k] ?? "\(k).png"
}

func loadFullPose(_ key: String) -> CGImage? {
    if let cached = fullPoseCache[key] { return cached }
    let fname = poseFileName(key)
    let path = "\(posesDir)/\(fname)"
    if let img = loadOptionalPNG(path) {
        fullPoseCache[key] = img
        return img
    }
    fullPoseCache[key] = nil
    return nil
}

struct PoseMetrics { let anchor: CGFloat; let body: CGFloat; let pad: CGFloat; let headW: CGFloat; let eyeD: CGFloat }
var poseMetricsCache: [String: PoseMetrics] = [:]
func poseMetrics(_ key: String, _ img: CGImage) -> PoseMetrics {
    if let m = poseMetricsCache[key] { return m }
    let w = img.width, h = img.height
    var buf = [UInt8](repeating: 0, count: w * h * 4)
    buf.withUnsafeMutableBytes { p in
        let c = CGContext(data: p.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
    }
    func op(_ x: Int, _ y: Int) -> Bool { buf[(y * w + x) * 4 + 3] > 128 }
    var top = h, bot = 0
    for y in 0..<h { for x in stride(from: 0, to: w, by: 2) where op(x, y) { top = min(top, y); bot = max(bot, y); break } }
    let y0 = bot - Int(Double(bot - top) * 0.18)
    var sx = 0.0, n = 0.0
    for y in max(0, y0)...bot { for x in 0..<w where op(x, y) { sx += Double(x); n += 1 } }
    let ax = n > 0 ? Int(sx / n) : w / 2
    let band = max(3, w / 14)
    var head = top
    outer: for y in 0..<h { for x in max(0, ax - band)...min(w - 1, ax + band) where op(x, y) { head = y; break outer } }
    let hy = min(h - 1, head + Int(Double(h) * 0.06))
    var hx = ax
    if !op(hx, hy) { for d in 1..<(w / 4) { if hx + d < w && op(hx + d, hy) { hx += d; break }; if hx - d >= 0 && op(hx - d, hy) { hx -= d; break } } }
    var l = hx, r = hx
    while l > 0 && op(l - 1, hy) { l -= 1 }
    while r < w - 1 && op(r + 1, hy) { r += 1 }

    var seen = [Bool](repeating: false, count: w * h)
    var blobs: [(n: Int, x: Double, y: Double)] = []
    for i in 0..<(w * h) where !seen[i] {
        let k = i * 4
        if buf[k + 3] < 200 || buf[k] < 230 || buf[k + 1] < 230 || buf[k + 2] < 230 { continue }
        var stack = [i]; seen[i] = true; var cnt = 0, bx = 0.0, by = 0.0
        while let j = stack.popLast() {
            cnt += 1; bx += Double(j % w); by += Double(j / w)
            for q in [j - 1, j + 1, j - w, j + w] where q >= 0 && q < w * h && !seen[q] {
                if abs(q % w - j % w) > 1 { continue }
                let kk = q * 4
                if buf[kk + 3] >= 200 && buf[kk] >= 230 && buf[kk + 1] >= 230 && buf[kk + 2] >= 230 { seen[q] = true; stack.append(q) }
            }
        }
        if cnt > 40 { blobs.append((cnt, bx / Double(cnt), by / Double(cnt))) }
    }
    blobs.sort { $0.n > $1.n }
    var eyeD: CGFloat = 0
    if blobs.count >= 2 && Double(blobs[1].n) > Double(blobs[0].n) * 0.4 {
        eyeD = CGFloat(hypot(blobs[0].x - blobs[1].x, blobs[0].y - blobs[1].y)) / CGFloat(h)
    }
    let m = PoseMetrics(anchor: CGFloat(ax) / CGFloat(w), body: CGFloat(max(1, bot - head)) / CGFloat(h), pad: CGFloat(h - 1 - bot) / CGFloat(h), headW: CGFloat(r - l + 1) / CGFloat(h), eyeD: eyeD)
    poseMetricsCache[key] = m
    return m
}

let poseScaleByHead: Set<String> = ["springend", "sitzend", "hockend", "kniend", "beine_ausgestreckt", "stuhl_sitzend", "seite_liegend"]

func poseDrawRect(_ key: String, _ img: CGImage, height: CGFloat) -> (w: CGFloat, h: CGFloat, dy: CGFloat, anchor: CGFloat) {
    let m = poseMetrics(key, img)
    let baseH = height / max(0.3, m.body)
    var dh = baseH
    if poseScaleByHead.contains(key) {
        let refKey = loadFullPose("standard") != nil ? "standard" : "hueften"
        if m.eyeD > 0.005, let ref = loadFullPose(refKey) {
            let rm = poseMetrics(refKey, ref)
            if rm.eyeD > 0.005 {
                let byEye = height * (rm.eyeD / rm.body) / m.eyeD
                dh = min(baseH * 1.20, max(baseH * 0.65, byEye))
            }
        } else if m.headW > 0.02 {
            dh = min(baseH * 1.20, height * 0.193 / m.headW)
        }
    }
    let dw = CGFloat(img.width) * dh / CGFloat(img.height)
    return (dw, dh, -m.pad * dh, m.anchor)
}

var characterTalks = themeBool("character", "talkDefault", fallback: true)
var characterShadow = themeBool("character", "shadowDefault", fallback: true)

func drawCharacterPose(_ ctx: CGContext, pose: String, cx: CGFloat, bottomY: CGFloat, height: CGFloat, globalT: Double, beatT: Double = 1.0, flipX: Bool = false) {
    let fallbackKey = loadFullPose("standard") != nil ? "standard" : (discoverPoseFiles().keys.sorted().first ?? "standard")
    let key = loadFullPose(pose) != nil ? pose : fallbackKey
    guard let img = loadFullPose(key) else { return }
    let pr = poseDrawRect(key, img, height: height)
    let anchor = pr.anchor, drawW = pr.w, drawH = pr.h
    ctx.saveGState()
    if characterShadow {
        ctx.setFillColor(col(60, 48, 36, 0.20))
        ctx.fillEllipse(in: CGRect(x: cx - drawW * 0.34, y: bottomY - 7, width: drawW * 0.68, height: 14))
    }
    ctx.translateBy(x: cx, y: bottomY)
    if flipX { ctx.scaleBy(x: -1, y: 1) }
    let fst = faceStateAt(globalT: globalT, beatT: beatT, cx: cx, flipX: flipX, gaze: nil, talk: characterTalks)
    ctx.draw(poseImageWithFace(key, img, fst), in: CGRect(x: -drawW * anchor, y: pr.dy, width: drawW, height: drawH))
    ctx.restoreGState()
}

func drawAvatar(_ ctx: CGContext, x: CGFloat, y: CGFloat, scale: CGFloat, pose: String, globalT: Double, beatT: Double, voiceAmp: Double) {
    let h = 1024.0 * scale
    let cx = x + 205.0 * scale
    drawCharacterPose(ctx, pose: pose, cx: cx, bottomY: y, height: h, globalT: globalT, beatT: beatT, flipX: false)
}

func applyCamera(_ ctx: CGContext, focus: CGPoint, zoom: CGFloat, panX: CGFloat = 0, panY: CGFloat = 0) {
    ctx.translateBy(x: focus.x + panX, y: focus.y + panY)
    ctx.scaleBy(x: zoom, y: zoom)
    ctx.translateBy(x: -focus.x, y: -focus.y)
}

func drawChapterChrome(_ ctx: CGContext, chapterNum: Int, totalChapters: Int, chapterTitle: String, globalProgress: Double) {
    let wf = CGFloat(W), hf = CGFloat(H)
    ctx.setFillColor(col(150, 138, 122, 0.30)); ctx.fill(CGRect(x: 0, y: hf - 5, width: wf, height: 5))
    ctx.setFillColor(accentColor); ctx.fill(CGRect(x: 0, y: hf - 5, width: wf * CGFloat(globalProgress), height: 5))
    if chapterTitle.hasPrefix("FRAGE ") || chapterTitle.hasPrefix("SCHRITT ") || chapterTitle.hasPrefix("KAPITEL ") {
        let parts = chapterTitle.components(separatedBy: " · ")
        let chipText = parts.first ?? chapterTitle
        let qText = parts.count > 1 ? parts.dropFirst().joined(separator: " · ") : ""
        let fChip = getFont(fontMono, 19.0)
        let fQ = getFont(fontMono, 20.0)
        let chipW = CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(CFAttributedStringCreate(nil, chipText as CFString, [kCTFontAttributeName: fChip] as CFDictionary)!), nil, nil, nil)) + 20
        let qW = qText.isEmpty ? 0 : CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(CFAttributedStringCreate(nil, qText as CFString, [kCTFontAttributeName: fQ] as CFDictionary)!), nil, nil, nil)) + 24
        let pillH: CGFloat = 38, pillY = hf - 58
        let uq = qText.uppercased()
        let isAlert = uq.contains("RISIK") || uq.contains("FEHLER") || uq.contains("WARN") || uq.contains("HAKEN")
        let chipCol = isAlert ? redMarker : accentColor
        if qW > 0 {
            fillRounded(ctx, CGRect(x: 24, y: pillY, width: chipW + qW + 6, height: pillH), radius: 19, fill: paperCream.copy(alpha: 0.94), stroke: paperEdge, lw: 1.3)
        }
        fillRounded(ctx, CGRect(x: 24, y: pillY, width: chipW, height: pillH), radius: 19, fill: chipCol)
        _ = drawText(ctx, chipText, x: 24 + chipW * 0.5, y: pillY + 10, size: 19.0, fontName: fontMono, color: paperCream, centered: true)
        if qW > 0 {
            _ = drawText(ctx, qText, x: 24 + chipW + 12, y: pillY + 10, size: 20.0, fontName: fontMono, color: inkBlack)
        }
    } else if chapterNum > 1 && chapterNum < totalChapters {
        let badge = chapterTitle
        let f = getFont(fontHeading, 21.0)
        let attr = CFAttributedStringCreate(nil, badge as CFString, [kCTFontAttributeName: f] as CFDictionary)!
        let tw = CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(attr), nil, nil, nil))
        fillRounded(ctx, CGRect(x: 24, y: hf - 58, width: tw + 34, height: 38), radius: 19, fill: paperCream.copy(alpha: 0.94), stroke: paperEdge, lw: 1.4)
        _ = drawText(ctx, badge, x: 41, y: hf - 47, size: 21.0, fontName: fontHeading, color: inkBlack)
    }
}

func drawQuestionIntroStage(_ ctx: CGContext, qBadge: String, line1: String, line2: String = "", pose: String = "nachdenklich", globalT: Double, localT: Double, accent: CGColor? = nil) {
    ctx.draw(bgHalo, in: CGRect(x: 0, y: 0, width: W, height: H))
    let ac = accent ?? accentColor
    let pop = easeOut(clamp01(localT / 0.28))
    let slideY = CGFloat((1.0 - pop) * 16.0)
    let cardW: CGFloat = 860, cardH: CGFloat = line2.isEmpty ? 132 : 162
    let cardY: CGFloat = (line2.isEmpty ? 506 : 488) + slideY
    let r = CGRect(x: (CGFloat(W) - cardW) * 0.5, y: cardY, width: cardW, height: cardH)

    ctx.saveGState()
    ctx.setAlpha(CGFloat(pop))
    drawPaperCard(ctx, r, radius: 18, fill: paperCream, stroke: ac, lw: 3.2, shadow: 14)
    let fb = getFont(fontMono, 13.0)
    let btw = CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(CFAttributedStringCreate(nil, qBadge as CFString, [kCTFontAttributeName: fb] as CFDictionary)!), nil, nil, nil))
    let badgeW = max(192, btw + 36)
    fillRounded(ctx, CGRect(x: r.midX - badgeW * 0.5, y: r.maxY - 34, width: badgeW, height: 26), radius: 13, fill: ac)
    _ = drawText(ctx, qBadge, x: r.midX, y: r.maxY - 27, size: 13, fontName: fontMono, color: paperCream, centered: true)
    if line2.isEmpty {
        _ = drawText(ctx, line1, x: r.midX, y: r.minY + 34, size: 38, fontName: fontImpact, color: inkBlack, centered: true)
    } else {
        _ = drawText(ctx, line1, x: r.midX, y: r.minY + 66, size: 36, fontName: fontImpact, color: inkBlack, centered: true)
        _ = drawText(ctx, line2, x: r.midX, y: r.minY + 22, size: 36, fontName: fontImpact, color: ac, centered: true)
    }
    ctx.restoreGState()

    drawCharacterPose(ctx, pose: pose, cx: CGFloat(W) * 0.5, bottomY: 28, height: 420, globalT: globalT, beatT: clamp01(localT / 0.35), flipX: false)
}

// =========================================================================
// POSE MOTION (SMOOTH SMEAR TRANSITION BETWEEN TWO POSES)
// =========================================================================
struct PoseMotionLayers { let stat: CGImage; let oldOnly: CGImage; let newOnly: CGImage; let oldJit: CGImage; let newJit: CGImage; let w: Int; let h: Int; let oldC: CGPoint; let newC: CGPoint }
var poseMotionCache: [String: PoseMotionLayers] = [:]

func poseMotionLayers(_ from: String, _ to: String, height: CGFloat, flipX: Bool) -> PoseMotionLayers? {
    let key = "\(from)|\(to)|\(Int(height))|\(flipX)"
    if let c = poseMotionCache[key] { return c }
    guard let a = loadFullPose(from), let b = loadFullPose(to) else { return nil }
    let ra = poseDrawRect(from, a, height: height), rb = poseDrawRect(to, b, height: height)
    let wa = ra.w, wb = rb.w, fa = ra.anchor, fb = rb.anchor
    let w = Int(ceil(2 * max(wa * max(fa, 1 - fa), wb * max(fb, 1 - fb)))) + 4
    let h = Int(ceil(max(ra.h + ra.dy, rb.h + rb.dy))) + 2
    func raster(_ img: CGImage, _ dw: CGFloat, _ anc: CGFloat, _ dh: CGFloat, _ dy: CGFloat) -> [UInt8] {
        var buf = [UInt8](repeating: 0, count: w * h * 4)
        buf.withUnsafeMutableBytes { p in
            let c = CGContext(data: p.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
            c.interpolationQuality = .high
            if flipX { c.translateBy(x: CGFloat(w), y: 0); c.scaleBy(x: -1, y: 1) }
            c.draw(img, in: CGRect(x: CGFloat(w) / 2 - dw * anc, y: dy, width: dw, height: dh))
        }
        return buf
    }
    let A = raster(a, wa, fa, ra.h, ra.dy), B = raster(b, wb, fb, rb.h, rb.dy)
    var S = [UInt8](repeating: 0, count: w * h * 4), O = S, N = S, OJ = S, NJ = S
    var oc = (0.0, 0.0, 0.0), nc = (0.0, 0.0, 0.0)
    var chg = [Bool](repeating: false, count: w * h)
    for i in 0..<(w * h) {
        let k = i * 4
        let aa = Int(A[k + 3]), ba = Int(B[k + 3])
        let same = abs(aa - ba) < 48 && abs(Int(A[k]) - Int(B[k])) + abs(Int(A[k + 1]) - Int(B[k + 1])) + abs(Int(A[k + 2]) - Int(B[k + 2])) < 70
        chg[i] = !same && (aa > 0 || ba > 0)
    }
    func morph(_ m: [Bool], _ r: Int, _ erode: Bool) -> [Bool] {
        var t = m, o = m
        for y in 0..<h { for x in 0..<w { var v = erode; for dx in -r...r { let xx = x + dx; let q = xx >= 0 && xx < w ? m[y * w + xx] : false; if erode { if !q { v = false; break } } else if q { v = true; break } }; t[y * w + x] = v } }
        for y in 0..<h { for x in 0..<w { var v = erode; for dy in -r...r { let yy = y + dy; let q = yy >= 0 && yy < h ? t[yy * w + x] : false; if erode { if !q { v = false; break } } else if q { v = true; break } }; o[y * w + x] = v } }
        return o
    }
    let core = morph(morph(chg, 5, true), 9, false)
    for i in 0..<(w * h) {
        let k = i * 4
        let aa = Int(A[k + 3]), ba = Int(B[k + 3])
        if !chg[i] { if ba > 0 { for j in 0..<4 { S[k + j] = B[k + j] } }; continue }
        if !core[i] {
            if aa > 0 { for j in 0..<4 { OJ[k + j] = A[k + j] } }
            if ba > 0 { for j in 0..<4 { NJ[k + j] = B[k + j] } }
            continue
        }
        if aa > 0 { for j in 0..<4 { O[k + j] = A[k + j] }; if aa > 128 { let x = Double(i % w), y = Double(i / w); oc = (oc.0 + x, oc.1 + y, oc.2 + 1) } }
        if ba > 0 { for j in 0..<4 { N[k + j] = B[k + j] }; if ba > 128 { let x = Double(i % w), y = Double(i / w); nc = (nc.0 + x, nc.1 + y, nc.2 + 1) } }
    }
    func mk(_ buf: [UInt8]) -> CGImage {
        let data = CFDataCreate(nil, buf, buf.count)!
        return CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4, space: srgb, bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue), provider: CGDataProvider(data: data)!, decode: nil, shouldInterpolate: true, intent: .defaultIntent)!
    }
    let oC = oc.2 > 0 ? CGPoint(x: oc.0 / oc.2, y: CGFloat(h) - oc.1 / oc.2) : CGPoint(x: CGFloat(w) / 2, y: CGFloat(h) / 2)
    let nC = nc.2 > 0 ? CGPoint(x: nc.0 / nc.2, y: CGFloat(h) - nc.1 / nc.2) : oC
    let L = PoseMotionLayers(stat: mk(S), oldOnly: mk(O), newOnly: mk(N), oldJit: mk(OJ), newJit: mk(NJ), w: w, h: h, oldC: oC, newC: nC)
    poseMotionCache[key] = L
    return L
}

func drawCharacterPoseMotion(_ ctx: CGContext, from: String, to: String, prog: Double, cx: CGFloat, bottomY: CGFloat, height: CGFloat, flipX: Bool = false) {
    let p = clamp01(prog)
    guard p > 0, p < 1, let L = poseMotionLayers(from, to, height: height, flipX: flipX) else {
        drawCharacterPose(ctx, pose: p >= 1 ? to : from, cx: cx, bottomY: bottomY, height: height, globalT: 0, flipX: flipX); return
    }
    let ox = cx - CGFloat(L.w) / 2, oy = bottomY
    let full = CGRect(x: ox, y: oy, width: CGFloat(L.w), height: CGFloat(L.h))
    let wa = CGFloat(easeInOut(p))
    let v = CGPoint(x: L.newC.x - L.oldC.x, y: L.newC.y - L.oldC.y)
    ctx.saveGState()
    if characterShadow {
        ctx.setFillColor(col(60, 48, 36, 0.20))
        ctx.fillEllipse(in: CGRect(x: cx - height * 0.12, y: bottomY - 7, width: height * 0.24, height: 14))
    }
    let len = hypot(v.x, v.y)
    if len > 8 {
        let ux = v.x / len, uy = v.y / len, nx = -uy, ny = ux
        let peak = CGFloat(sin(p * .pi))
        let tip = CGPoint(x: ox + L.newC.x - v.x * (1 - wa) * 0.35, y: oy + L.newC.y - v.y * (1 - wa) * 0.35)
        ctx.setLineCap(.round); ctx.setLineWidth(3.2); ctx.setStrokeColor(inkBlack.copy(alpha: 0.72 * peak)!)
        for (i, off) in [-22.0, 0.0, 22.0].enumerated() {
            let o = CGFloat(off), back = len * (0.55 + 0.15 * CGFloat(i % 2))
            let s0 = CGPoint(x: tip.x - ux * 30 + nx * o, y: tip.y - uy * 30 + ny * o)
            ctx.move(to: s0); ctx.addLine(to: CGPoint(x: s0.x - ux * back, y: s0.y - uy * back))
        }
        ctx.strokePath()
    }
    ctx.draw(L.stat, in: full)
    ctx.setAlpha(1 - max(0, 2 * wa - 1)); ctx.draw(L.oldJit, in: full)
    ctx.setAlpha(min(1, 2 * wa)); ctx.draw(L.newJit, in: full)
    for s in 0..<4 {
        let f = CGFloat(s) / 4.0
        ctx.setAlpha((1 - wa) * (1 - f * 0.7) / CGFloat(1 + s))
        ctx.draw(L.oldOnly, in: full.offsetBy(dx: v.x * wa * 0.35 * (1 + f), dy: v.y * wa * 0.35 * (1 + f)))
        ctx.setAlpha(wa * (1 - f * 0.7) / CGFloat(1 + s) * (s == 0 ? 1.6 : 1))
        ctx.draw(L.newOnly, in: full.offsetBy(dx: -v.x * (1 - wa) * 0.35 * (1 + f), dy: -v.y * (1 - wa) * 0.35 * (1 + f)))
    }
    ctx.restoreGState()
}

func drawCharacterPoseSequence(_ ctx: CGContext, _ seq: [(String, Double)], t: Double, cx: CGFloat, bottomY: CGFloat, height: CGFloat, globalT: Double, flipX: Bool = false, dur: Double = 0.22) {
    var idx = 0
    for (i, s) in seq.enumerated() where t >= s.1 { idx = i }
    if idx + 1 < seq.count, t >= seq[idx + 1].1 - 0.0001 { idx += 1 }
    if idx > 0 && t < seq[idx].1 + dur {
        drawCharacterPoseMotion(ctx, from: seq[idx - 1].0, to: seq[idx].0, prog: (t - seq[idx].1) / dur, cx: cx, bottomY: bottomY, height: height, flipX: flipX)
    } else {
        drawCharacterPose(ctx, pose: seq[idx].0, cx: cx, bottomY: bottomY, height: height, globalT: globalT, beatT: t, flipX: flipX)
    }
}

// =========================================================================
// OPTIONAL LIVING FACE (ACTIVE ONLY WHEN <posesDir>/gesicht.json EXISTS)
// =========================================================================
struct FaceEye { let hull: [CGPoint]; let pupil: CGPoint; let pr: CGFloat; let c: CGPoint; let w: CGFloat; var canon: CGPoint? = nil }
let pupilUp: CGFloat = 0.12
struct FaceData {
    let eyes: [FaceEye]; let ed: CGFloat; let mouthC: CGPoint; let mouthW: CGFloat; let mouthA: CGFloat; var eyeA: CGFloat = 0; var skin: CGColor = col(230, 230, 230)
    func canonPupil(_ e: FaceEye) -> CGPoint { e.canon ?? CGPoint(x: e.c.x + sin(eyeA) * pupilUp * e.w, y: e.c.y - cos(eyeA) * pupilUp * e.w) }
    var needsPupilFix: Bool { eyes.contains { hypot($0.pupil.x - canonPupil($0).x, $0.pupil.y - canonPupil($0).y) > 0.015 * $0.w } }
}
var faceTable: [String: FaceData]? = nil
let faceInk = col(26, 20, 16), faceTongue = col(206, 76, 58), faceMouthIn = col(70, 28, 22)

func faceData(_ key: String) -> FaceData? {
    if faceTable == nil {
        faceTable = [:]
        let p = "\(posesDir)/gesicht.json"
        if let d = FileManager.default.contents(atPath: p), let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] {
            for (name, v) in j {
                guard let o = v as? [String: Any], let es = o["eyes"] as? [[String: Any]], let m = o["mouth"] as? [String: Any],
                      let ed = o["eyeDist"] as? Double, let mc = m["c"] as? [Double], let mw = m["w"] as? Double, let ma = m["angle"] as? Double else { continue }
                var eyes: [FaceEye] = []
                for e in es {
                    guard let hull = e["hull"] as? [[Double]], let pu = e["pupil"] as? [Double], let c = e["c"] as? [Double], let w = e["w"] as? Double else { continue }
                    let pc = e["pupilCanon"] as? [Double]
                    eyes.append(FaceEye(hull: hull.map { CGPoint(x: $0[0], y: $0[1]) }, pupil: CGPoint(x: pu[0], y: pu[1]), pr: CGFloat(pu[2]), c: CGPoint(x: c[0], y: c[1]), w: CGFloat(w), canon: pc.map { CGPoint(x: $0[0], y: $0[1]) }))
                }
                faceTable![name] = FaceData(eyes: eyes, ed: CGFloat(ed), mouthC: CGPoint(x: mc[0], y: mc[1]), mouthW: CGFloat(mw), mouthA: CGFloat(ma), eyeA: CGFloat((o["eyeAngle"] as? Double) ?? 0), skin: (o["skin"] as? [Double]).map { col(CGFloat($0[0]), CGFloat($0[1]), CGFloat($0[2])) } ?? col(230, 230, 230))
            }
        }
    }
    return faceTable?[poseFileName(key)]
}

struct FaceState: Hashable { var mouth = 0; var blink = 0; var gaze = 0 }
func faceStateAt(globalT: Double, beatT: Double, cx: CGFloat, flipX: Bool, gaze: Int?, talk: Bool) -> FaceState {
    var s = FaceState()
    if talk {
        let f = Int(globalT * Double(fps))
        let a = max(voiceAmpAt(f), 0.6 * voiceAmpAt(f - 1))
        s.mouth = a < 0.22 ? 0 : (a < 0.5 ? 1 : (a < 0.8 ? 2 : 3))
    }
    let period = 3.6, k = floor(globalT / period)
    let jitter = Double((Int(k) &* 2654435761) & 1023) / 1023.0 * 1.6
    let bt = globalT - (k * period + 0.8 + jitter)
    if bt >= 0 && bt < 3.0 / Double(fps) { s.blink = 2 }
    s.gaze = 0
    return s
}

var faceImageCache: [String: CGImage] = [:]
func poseImageWithFace(_ key: String, _ img: CGImage, _ st: FaceState) -> CGImage {
    guard let fd = faceData(key), st != FaceState() || fd.needsPupilFix else { return img }
    let ck = "\(key)|\(st.mouth)|\(st.blink)|\(st.gaze)"
    if let c = faceImageCache[ck] { return c }
    let w = img.width, h = img.height
    guard let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return img }
    c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
    let H = CGFloat(h)
    func P(_ p: CGPoint) -> CGPoint { CGPoint(x: p.x, y: H - p.y) }
    c.setLineCap(.round); c.setLineJoin(.round)
    for e in fd.eyes {
        let path = CGMutablePath(); path.addLines(between: e.hull.map(P)); path.closeSubpath()
        c.saveGState(); c.addPath(path); c.clip()
        if st.blink > 0 {
            let box = path.boundingBoxOfPath
            c.setFillColor(fd.skin)
            if st.blink == 2 { c.fill(box.insetBy(dx: -2, dy: -2)) } else { c.fill(CGRect(x: box.minX - 2, y: box.midY - box.height * 0.1, width: box.width + 4, height: box.height)) }
            c.restoreGState()
            if st.blink == 2 { c.addPath(path); c.setStrokeColor(fd.skin); c.setLineWidth(5); c.strokePath() }
            let y = st.blink == 2 ? box.minY + box.height * 0.35 : box.midY - box.height * 0.1
            c.setStrokeColor(faceInk); c.setLineWidth(max(3, fd.ed * 0.035))
            c.move(to: CGPoint(x: box.minX + 2, y: y + 3)); c.addQuadCurve(to: CGPoint(x: box.maxX - 2, y: y + 3), control: CGPoint(x: box.midX, y: y - box.height * 0.18)); c.strokePath()
            continue
        }
        if fd.needsPupilFix && e.pr > 2 {
            c.setFillColor(col(255, 255, 255)); c.fill(path.boundingBoxOfPath.insetBy(dx: -2, dy: -2))
            let pc = P(fd.canonPupil(e))
            c.setFillColor(faceInk); c.fillEllipse(in: CGRect(x: pc.x - e.pr, y: pc.y - e.pr, width: 2 * e.pr, height: 2 * e.pr))
        }
        c.restoreGState()
    }
    if st.mouth > 0 {
        let mc = P(fd.mouthC)
        c.saveGState(); c.translateBy(x: mc.x, y: mc.y); c.rotate(by: -fd.mouthA)
        let mw = fd.mouthW
        c.setFillColor(fd.skin); c.fillEllipse(in: CGRect(x: -mw / 2 - 6, y: -9, width: mw + 12, height: 18))
        let oh = fd.ed * [0, 0.085, 0.15, 0.22][st.mouth], ow = mw * [1, 0.66, 0.62, 0.56][st.mouth]
        let r = CGRect(x: -ow / 2, y: -oh * 0.75, width: ow, height: oh)
        let mp = CGPath(roundedRect: r, cornerWidth: min(ow, oh) * 0.48, cornerHeight: min(ow, oh) * 0.48, transform: nil)
        c.addPath(mp); c.setFillColor(faceMouthIn); c.fillPath()
        if st.mouth >= 2 { c.saveGState(); c.addPath(mp); c.clip(); c.setFillColor(faceTongue); c.fillEllipse(in: CGRect(x: -ow * 0.32, y: r.minY - oh * 0.25, width: ow * 0.64, height: oh * 0.6)); c.restoreGState() }
        c.addPath(mp); c.setStrokeColor(faceInk); c.setLineWidth(max(3, fd.ed * 0.032)); c.strokePath()
        c.restoreGState()
    }
    guard let out = c.makeImage() else { return img }
    if faceImageCache.count > 400 { faceImageCache.removeAll() }
    faceImageCache[ck] = out
    return out
}

func drawPoseByEyes(_ ctx: CGContext, pose: String, eyeMid: CGPoint, eyeDist: CGFloat, rotation: CGFloat = 0, flipX: Bool = false, globalT: Double, beatT: Double, gaze: Int? = nil) {
    let key = loadFullPose(pose) != nil ? pose : "standard"
    guard let img = loadFullPose(key), let fd = faceData(key), fd.eyes.count == 2 else {
        drawCharacterPose(ctx, pose: key, cx: eyeMid.x, bottomY: eyeMid.y - 300, height: eyeDist * 5.2, globalT: globalT, beatT: beatT, flipX: flipX)
        return
    }
    let st = faceStateAt(globalT: globalT, beatT: beatT, cx: eyeMid.x, flipX: flipX, gaze: gaze, talk: characterTalks)
    let im = poseImageWithFace(key, img, st)
    let s = eyeDist / fd.ed, ih = CGFloat(img.height)
    let mx = (fd.eyes[0].c.x + fd.eyes[1].c.x) / 2, my = ih - (fd.eyes[0].c.y + fd.eyes[1].c.y) / 2
    ctx.saveGState()
    ctx.translateBy(x: eyeMid.x, y: eyeMid.y); ctx.rotate(by: rotation)
    if flipX { ctx.scaleBy(x: -1, y: 1) }
    ctx.scaleBy(x: s, y: s)
    ctx.draw(im, in: CGRect(x: -mx, y: -my, width: CGFloat(img.width), height: ih))
    ctx.restoreGState()
}

func drawCharacterCloseup(_ ctx: CGContext, pose: String, cx: CGFloat, eyeY: CGFloat, eyeDist: CGFloat, globalT: Double, beatT: Double, gaze: Int? = nil, flipX: Bool = false) {
    drawPoseByEyes(ctx, pose: pose, eyeMid: CGPoint(x: cx, y: eyeY), eyeDist: eyeDist, flipX: flipX, globalT: globalT, beatT: beatT, gaze: gaze)
}

func drawCharacterPeek(_ ctx: CGContext, pose: String = "standard", edge: String, prog: Double, along: CGFloat, eyeDist: CGFloat, globalT: Double, beatT: Double) {
    let p = CGFloat(easeOut(prog))
    switch edge {
    case "left":
        drawPoseByEyes(ctx, pose: pose, eyeMid: CGPoint(x: lerp(-1.6 * eyeDist, 1.25 * eyeDist, p), y: along), eyeDist: eyeDist, rotation: -0.32, globalT: globalT, beatT: beatT, gaze: 2)
    case "bottom":
        drawPoseByEyes(ctx, pose: pose, eyeMid: CGPoint(x: along, y: lerp(-1.4 * eyeDist, 1.2 * eyeDist, p)), eyeDist: eyeDist, globalT: globalT, beatT: beatT, gaze: 0)
    default:
        drawPoseByEyes(ctx, pose: pose, eyeMid: CGPoint(x: CGFloat(W) + lerp(1.6 * eyeDist, -1.25 * eyeDist, p), y: along), eyeDist: eyeDist, rotation: 0.32, globalT: globalT, beatT: beatT, gaze: -2)
    }
}

// =========================================================================
// WORD-SYNCED HIGHLIGHTS & COUNTERS
// =========================================================================
func wordBeat(_ globalT: Double, at cue: Double, dur: Double = 0.38) -> Double {
    clamp01((globalT - cue) / max(0.05, dur))
}

func drawHighlighter(_ ctx: CGContext, _ rect: CGRect, prog: Double, color: CGColor = yellowSticky, alpha: CGFloat = 0.62) {
    let p = CGFloat(easeOut(clamp01(prog)))
    guard p > 0.01 else { return }
    let w = rect.width * p
    let skew: CGFloat = min(10.0, rect.height * 0.22)
    ctx.saveGState()
    ctx.setAlpha(alpha)
    ctx.setFillColor(color)
    let path = CGMutablePath()
    path.move(to: CGPoint(x: rect.minX, y: rect.minY + 2))
    path.addLine(to: CGPoint(x: rect.minX + w, y: rect.minY))
    path.addLine(to: CGPoint(x: rect.minX + w + skew, y: rect.maxY - 2))
    path.addLine(to: CGPoint(x: rect.minX + skew, y: rect.maxY))
    path.closeSubpath()
    ctx.addPath(path); ctx.fillPath()
    ctx.restoreGState()
}

@discardableResult
func drawAnimatedCounter(_ ctx: CGContext, from: Double = 0.0, to: Double, prefix: String = "", suffix: String = "",
                         decimals: Int = 0, prog: Double, x: CGFloat, y: CGFloat, size: CGFloat,
                         fontName: String = fontImpact, color: CGColor = inkBlack, centered: Bool = false) -> CGFloat {
    let p = easeOut(clamp01(prog))
    let val = from + (to - from) * p
    let nf = NumberFormatter()
    nf.numberStyle = .decimal
    nf.groupingSeparator = "."
    nf.decimalSeparator = ","
    let formatted: String
    if decimals <= 0 {
        formatted = nf.string(from: NSNumber(value: Int(round(val)))) ?? "\(Int(round(val)))"
    } else {
        nf.minimumFractionDigits = decimals
        nf.maximumFractionDigits = decimals
        formatted = nf.string(from: NSNumber(value: val)) ?? String(format: "%.\(decimals)f", val)
    }
    let label = "\(prefix)\(formatted)\(suffix)"
    let pop = (p > 0.85 && p < 1.0) ? (1.0 + 0.06 * sin((p - 0.85) / 0.15 * .pi)) : 1.0
    ctx.saveGState()
    if abs(pop - 1.0) > 0.001 {
        ctx.translateBy(x: x, y: y + size * 0.35)
        ctx.scaleBy(x: CGFloat(pop), y: CGFloat(pop))
        ctx.translateBy(x: -x, y: -(y + size * 0.35))
    }
    let w = drawText(ctx, label, x: x, y: y, size: size, fontName: fontName, color: color, centered: centered)
    ctx.restoreGState()
    return w
}

func drawWordPopBadge(_ ctx: CGContext, text: String, center: CGPoint, globalT: Double, cue: Double,
                      fill: CGColor = accentColor, textColor: CGColor = paperCream, size: CGFloat = 20) {
    let p = easeBack(wordBeat(globalT, at: cue, dur: 0.34))
    guard p > 0.01 else { return }
    let estW = max(110, CGFloat(text.count) * size * 0.68 + 34)
    let estH = size * 1.9
    ctx.saveGState()
    ctx.translateBy(x: center.x, y: center.y)
    ctx.scaleBy(x: 0.72 + 0.28 * CGFloat(p), y: 0.72 + 0.28 * CGFloat(p))
    let r = CGRect(x: -estW / 2, y: -estH / 2, width: estW, height: estH)
    fillRounded(ctx, r, radius: 8, fill: fill, stroke: inkBlack, lw: 2.0)
    _ = drawText(ctx, text, x: 0, y: -size * 0.36, size: size, fontName: fontImpact, color: textColor, centered: true)
    ctx.restoreGState()
}

// =========================================================================
// BADGE LOGOS & GENERIC RESEARCH / DATA BUILDING BLOCKS
// =========================================================================
private var logoCache: [String: CGImage?] = [:]
func drawBadgeLogo(_ ctx: CGContext, key: String, in rect: CGRect, bg: CGColor? = col(255, 255, 255), border: CGColor? = paperEdge, pad: CGFloat = 8) {
    let k = key.uppercased()
    let img: CGImage?
    if let cached = logoCache[k] {
        img = cached
    } else {
        let loaded = loadOptionalPNG("\(logosDir)/\(k).png") ?? loadOptionalPNG("\(logosDir)/\(key).png")
        logoCache[k] = loaded
        img = loaded
    }
    if let bg = bg {
        fillRounded(ctx, rect, radius: 10, fill: bg, stroke: border, lw: 1.8)
    }
    if let im = img {
        let inner = rect.insetBy(dx: pad, dy: pad)
        let iw = CGFloat(im.width), ih = CGFloat(im.height)
        let s = min(inner.width / max(1, iw), inner.height / max(1, ih))
        let dw = iw * s, dh = ih * s
        let dr = CGRect(x: inner.midX - dw / 2, y: inner.midY - dh / 2, width: dw, height: dh)
        ctx.saveGState(); ctx.interpolationQuality = .high; ctx.draw(im, in: dr); ctx.restoreGState()
    } else {
        let txtColor = (bg == nil) ? inkBlack : col(28, 24, 20)
        _ = drawText(ctx, k, x: rect.midX, y: rect.midY - 8, size: min(20, rect.height * 0.34), fontName: fontImpact, color: txtColor, centered: true)
    }
}

func drawSpotlightDim(_ ctx: CGContext, focusRect: CGRect, prog: Double, dimAlpha: CGFloat = 0.56, borderColor: CGColor = accentColor) {
    let p = CGFloat(easeInOut(clamp01(prog)))
    guard p > 0.01 else { return }
    ctx.saveGState()
    let path = CGMutablePath()
    path.addRect(CGRect(x: 0, y: 0, width: CGFloat(W), height: CGFloat(H)))
    let hole = CGPath(roundedRect: focusRect, cornerWidth: 12, cornerHeight: 12, transform: nil)
    path.addPath(hole)
    ctx.addPath(path)
    ctx.setFillColor(col(20, 16, 12, dimAlpha * p))
    ctx.fillPath(using: .evenOdd)
    ctx.setStrokeColor(borderColor.copy(alpha: p) ?? borderColor)
    ctx.setLineWidth(3.6)
    ctx.addPath(hole); ctx.strokePath()
    ctx.restoreGState()
}

func drawQuoteHighlightCard(_ ctx: CGContext, lines: [String], highlightIdx: Int, source: String,
                            badgeKey: String? = nil, rect: CGRect, prog: Double, hlProg: Double) {
    let p = easeOut(clamp01(prog))
    guard p > 0.01 else { return }
    ctx.saveGState()
    ctx.setAlpha(CGFloat(p))
    drawPaperCard(ctx, rect, radius: 12, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 10)
    fillRounded(ctx, CGRect(x: rect.minX + 24, y: rect.maxY - 46, width: 175, height: 26), radius: 5, fill: inkBlack)
    _ = drawText(ctx, "PRIMÄRQUELLE", x: rect.minX + 111, y: rect.maxY - 39, size: 12, fontName: fontMono, color: paperCream, centered: true)
    if let bk = badgeKey {
        drawBadgeLogo(ctx, key: bk, in: CGRect(x: rect.maxX - 84, y: rect.maxY - 84, width: 62, height: 62), bg: paperCream, border: paperEdge, pad: 7)
    }
    let startY = rect.maxY - 96
    let lineH: CGFloat = 38
    for (i, line) in lines.enumerated() {
        let ly = startY - CGFloat(i) * lineH
        if i == highlightIdx {
            drawHighlighter(ctx, CGRect(x: rect.minX + 22, y: ly - 6, width: rect.width - 68, height: 32), prog: hlProg, color: yellowSticky, alpha: 0.65)
        }
        _ = drawText(ctx, line, x: rect.minX + 26, y: ly, size: 21, fontName: i == highlightIdx ? fontDisplay : fontItalic, color: inkBlack)
    }
    _ = drawText(ctx, "Quelle: \(source)", x: rect.minX + 26, y: rect.minY + 20, size: 14, fontName: fontMono, color: inkMuted)
    ctx.restoreGState()
}

func drawThreeBucketBoard(_ ctx: CGContext, buckets: [(title: String, sub: String, tags: [String], color: CGColor)],
                          rect: CGRect, prog: Double) {
    guard buckets.count == 3 else { return }
    let gap: CGFloat = 24
    let colW = (rect.width - gap * 2) / 3.0
    for (i, b) in buckets.enumerated() {
        let bp = easeBack(clamp01((prog - Double(i) * 0.18) / 0.55))
        guard bp > 0.01 else { continue }
        let x0 = rect.minX + CGFloat(i) * (colW + gap)
        let r = CGRect(x: x0, y: rect.minY, width: colW, height: rect.height)
        ctx.saveGState()
        ctx.translateBy(x: r.midX, y: r.midY)
        ctx.scaleBy(x: 0.88 + 0.12 * CGFloat(bp), y: 0.88 + 0.12 * CGFloat(bp))
        let lr = CGRect(x: -r.width / 2, y: -r.height / 2, width: r.width, height: r.height)
        drawPaperCard(ctx, lr, radius: 12, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 10)
        fillRounded(ctx, CGRect(x: lr.minX + 18, y: lr.maxY - 54, width: lr.width - 36, height: 34), radius: 7, fill: b.color)
        _ = drawText(ctx, b.title, x: 0, y: lr.maxY - 44, size: 18, fontName: fontImpact, color: paperCream, centered: true)
        _ = drawText(ctx, b.sub, x: 0, y: lr.maxY - 90, size: 17, fontName: fontDisplay, color: inkMuted, centered: true)

        let tags = Array(b.tags.prefix(4))
        let lSize: CGFloat = 68
        let cols = min(2, max(1, tags.count))
        for (li, tk) in tags.enumerated() {
            let cxIdx = li % cols, cyIdx = li / cols
            let totalW = CGFloat(cols) * lSize + CGFloat(cols - 1) * 16
            let lx = -totalW / 2 + CGFloat(cxIdx) * (lSize + 16)
            let ly = lr.minY + 120 - CGFloat(cyIdx) * (lSize + 16)
            drawBadgeLogo(ctx, key: tk, in: CGRect(x: lx, y: ly, width: lSize, height: lSize), bg: bgLight, border: paperEdge, pad: 8)
        }
        ctx.restoreGState()
    }
}

func drawBlindRevealTable(_ ctx: CGContext, headers: [String], rows: [(badge: String, label: String, cells: [String])],
                          hiddenPrefix: String = "PUNKT", rect: CGRect, numProg: Double, logoProg: Double) {
    drawPaperCard(ctx, rect, radius: 12, fill: paperCream, stroke: inkBlack, lw: 2.4, shadow: 12)
    let colCount = max(2, headers.count)
    let firstColW = rect.width * 0.32
    let otherColW = (rect.width - firstColW - 36) / CGFloat(colCount - 1)
    let hdrY = rect.maxY - 54
    fillRounded(ctx, CGRect(x: rect.minX + 14, y: hdrY, width: rect.width - 28, height: 40), radius: 7, fill: inkBlack)
    for (ci, h) in headers.enumerated() {
        let hx = ci == 0 ? rect.minX + 34 : rect.minX + 18 + firstColW + CGFloat(ci - 1) * otherColW + otherColW * 0.5
        _ = drawText(ctx, h, x: hx, y: hdrY + 13, size: 15, fontName: fontMono, color: paperCream, centered: ci > 0)
    }

    let rowH = min(86.0, (rect.height - 76) / CGFloat(max(1, rows.count)))
    for (ri, row) in rows.enumerated() {
        let ry = hdrY - 12 - CGFloat(ri + 1) * rowH
        let np = easeOut(clamp01((numProg - Double(ri) * 0.14) / 0.45))
        guard np > 0.01 else { continue }
        let rowBg = (ri % 2 == 0) ? bgLight.copy(alpha: 0.65)! : paperCream
        fillRounded(ctx, CGRect(x: rect.minX + 14, y: ry + 4, width: rect.width - 28, height: rowH - 8), radius: 8, fill: rowBg, stroke: paperEdge, lw: 1.2)

        ctx.saveGState()
        ctx.setAlpha(CGFloat(np))
        for (ci, val) in row.cells.enumerated() {
            let cx = rect.minX + 18 + firstColW + CGFloat(ci) * otherColW + otherColW * 0.5
            _ = drawText(ctx, val, x: cx, y: ry + rowH * 0.36, size: 22, fontName: fontImpact, color: inkBlack, centered: true)
        }
        ctx.restoreGState()

        let lp = easeBack(clamp01((logoProg - Double(ri) * 0.20) / 0.40))
        if lp > 0.01 {
            ctx.saveGState()
            ctx.setAlpha(CGFloat(clamp01(lp)))
            let lSz = min(52.0, rowH - 20)
            drawBadgeLogo(ctx, key: row.badge, in: CGRect(x: rect.minX + 26, y: ry + (rowH - lSz) / 2, width: lSz, height: lSz), bg: bgLight, border: paperEdge, pad: 6)
            _ = drawText(ctx, row.label, x: rect.minX + 36 + lSz, y: ry + rowH * 0.36, size: 21, fontName: fontDisplay, color: inkBlack)
            ctx.restoreGState()
        } else {
            _ = drawText(ctx, "\(hiddenPrefix) #\(ri + 1)  ?", x: rect.minX + 34, y: ry + rowH * 0.36, size: 19, fontName: fontMono, color: inkMuted)
        }
    }
}

func drawVerdictDossier(_ ctx: CGContext, tag: String, title: String, badgeKey: String? = nil,
                        pillars: [(label: String, note: String, score: Int, color: CGColor)],
                        verdict: String, rect: CGRect, prog: Double, stampProg: Double) {
    drawPaperCard(ctx, rect, radius: 14, fill: paperCream, stroke: inkBlack, lw: 2.8, shadow: 14)
    let tagW = max(180, CGFloat(tag.count) * 9.5 + 36)
    fillRounded(ctx, CGRect(x: rect.minX + 26, y: rect.maxY - 56, width: tagW, height: 32), radius: 6, fill: accentColor)
    _ = drawText(ctx, tag, x: rect.minX + 26 + tagW * 0.5, y: rect.maxY - 46, size: 13, fontName: fontMono, color: paperCream, centered: true)

    if let bk = badgeKey {
        drawBadgeLogo(ctx, key: bk, in: CGRect(x: rect.maxX - 96, y: rect.maxY - 98, width: 72, height: 72), bg: bgLight, border: inkBlack, pad: 8)
    }
    _ = drawText(ctx, title, x: rect.minX + 26, y: rect.maxY - 106, size: 36, fontName: fontImpact, color: inkBlack)

    let rowTop = rect.maxY - 148
    let rowStep: CGFloat = 78
    for (i, pItem) in pillars.prefix(4).enumerated() {
        let rp = easeOut(clamp01((prog - Double(i) * 0.18) / 0.45))
        guard rp > 0.01 else { continue }
        let ry = rowTop - CGFloat(i) * rowStep
        let r = CGRect(x: rect.minX + 26, y: ry - 52, width: rect.width - 52, height: 64)
        fillRounded(ctx, r, radius: 9, fill: bgLight.copy(alpha: 0.70)!, stroke: paperEdge, lw: 1.5)
        _ = drawText(ctx, pItem.label, x: r.minX + 18, y: r.minY + 34, size: 18, fontName: fontImpact, color: inkBlack)
        _ = drawText(ctx, pItem.note, x: r.minX + 18, y: r.minY + 11, size: 15, fontName: fontDisplay, color: inkMuted)

        let barW: CGFloat = 190
        let barX = r.maxX - barW - 72
        fillRounded(ctx, CGRect(x: barX, y: r.minY + 22, width: barW, height: 18), radius: 6, fill: bgBase.copy(alpha: 0.55)!)
        let fillW = barW * CGFloat(min(10, max(0, pItem.score))) / 10.0 * CGFloat(rp)
        fillRounded(ctx, CGRect(x: barX, y: r.minY + 22, width: max(8, fillW), height: 18), radius: 6, fill: pItem.color)
        _ = drawAnimatedCounter(ctx, from: 0, to: Double(pItem.score), suffix: "/10", prog: rp,
                                x: r.maxX - 36, y: r.minY + 20, size: 20, fontName: fontImpact, color: inkBlack, centered: true)
    }
    if stampProg > 0.01 {
        drawRubberStamp(ctx, text: verdict, center: CGPoint(x: rect.midX, y: rect.minY + 56), angle: -0.07, prog: stampProg)
    }
}

func drawPunchlineStat(_ ctx: CGContext, bigValue: String, label: String, sub: String = "",
                       accent: CGColor = redMarker, prog: Double) {
    let p = easeBack(clamp01(prog))
    guard p > 0.01 else { return }
    let cardR = CGRect(x: 130, y: 155, width: CGFloat(W) - 260, height: CGFloat(H) - 310)
    ctx.saveGState()
    ctx.translateBy(x: cardR.midX, y: cardR.midY)
    ctx.scaleBy(x: 0.84 + 0.16 * CGFloat(p), y: 0.84 + 0.16 * CGFloat(p))
    let lr = CGRect(x: -cardR.width / 2, y: -cardR.height / 2, width: cardR.width, height: cardR.height)
    drawPaperCard(ctx, lr, radius: 18, fill: paperCream, stroke: inkBlack, lw: 3.2, shadow: 16)
    fillRounded(ctx, CGRect(x: -180, y: lr.maxY - 56, width: 360, height: 36), radius: 8, fill: accent)
    _ = drawText(ctx, label.uppercased(), x: 0, y: lr.maxY - 45, size: 16, fontName: fontMono, color: paperCream, centered: true)
    drawHighlighter(ctx, CGRect(x: -360, y: -38, width: 720, height: 96), prog: clamp01((prog - 0.18) / 0.55), color: yellowSticky, alpha: 0.58)
    _ = drawText(ctx, bigValue, x: 0, y: -26, size: 108, fontName: fontImpact, color: inkBlack, centered: true)
    if !sub.isEmpty {
        _ = drawText(ctx, sub, x: 0, y: lr.minY + 44, size: 26, fontName: fontDisplay, color: inkMuted, centered: true)
    }
    ctx.restoreGState()
}

func drawLineChart(_ ctx: CGContext, title: String, points: [(label: String, value: Double)], rect: CGRect, prog: Double,
                   unitPrefix: String = "", unitSuffix: String = "", lineCol: CGColor = accentColor, sourceText: String? = nil) {
    fillRounded(ctx, rect, radius: 18, fill: paperCream, stroke: paperEdge, lw: 2.2)
    _ = drawText(ctx, title, x: rect.minX + 28, y: rect.maxY - 40, size: 22, fontName: fontMono, color: inkBlack)
    guard points.count >= 2 else { return }

    let plot = CGRect(x: rect.minX + 84, y: rect.minY + 62, width: rect.width - 130, height: rect.height - 136)
    let lo = points.map(\.value).min() ?? 0
    let hi = points.map(\.value).max() ?? 100
    let rawStep = max(1e-6, (hi - lo) / 4.0)
    let mag = pow(10.0, floor(log10(rawStep)))
    let step = [1.0, 2.0, 2.5, 5.0, 10.0].map { $0 * mag }.first { $0 >= rawStep } ?? 10 * mag
    let minV = max(0, floor(lo / step) * step), maxV = ceil(max(hi, minV + step) * 1.06 / step) * step

    var v = minV
    while v <= maxV + 1e-6 {
        let gy = plot.minY + CGFloat((v - minV) / max(1e-6, maxV - minV)) * plot.height
        ctx.saveGState(); ctx.setStrokeColor(paperEdge.copy(alpha: 0.45)!); ctx.setLineWidth(1.2)
        ctx.move(to: CGPoint(x: plot.minX, y: gy)); ctx.addLine(to: CGPoint(x: plot.maxX, y: gy)); ctx.strokePath(); ctx.restoreGState()
        _ = drawText(ctx, "\(unitPrefix)\(Int(round(v)))\(unitSuffix)", x: plot.minX - 38, y: gy - 6, size: 13, fontName: fontMono, color: inkMuted, centered: true)
        v += step
    }

    let coords: [CGPoint] = points.enumerated().map { idx, pt in
        let fx = CGFloat(idx) / CGFloat(max(1, points.count - 1))
        let fy = CGFloat(clamp01((pt.value - minV) / max(1e-6, maxV - minV)))
        return CGPoint(x: plot.minX + fx * plot.width, y: plot.minY + fy * plot.height)
    }
    let labelEvery = max(1, points.count / 6)
    for (idx, pt) in points.enumerated() where idx % labelEvery == 0 || idx == points.count - 1 {
        _ = drawText(ctx, pt.label, x: coords[idx].x, y: plot.minY - 26, size: 13, fontName: fontMono, color: inkMuted, centered: true)
    }

    let reveal = Double(coords.count - 1) * clamp01(prog)
    let full = Int(floor(reveal)), rem = reveal - Double(full)
    var drawn = Array(coords.prefix(full + 1))
    if full < coords.count - 1 && rem > 0.001 {
        let a = coords[full], b = coords[full + 1]
        drawn.append(CGPoint(x: a.x + (b.x - a.x) * CGFloat(rem), y: a.y + (b.y - a.y) * CGFloat(rem)))
    }
    if drawn.count >= 2 {
        ctx.saveGState(); ctx.beginPath()
        ctx.move(to: CGPoint(x: drawn[0].x, y: plot.minY))
        for p in drawn { ctx.addLine(to: p) }
        ctx.addLine(to: CGPoint(x: drawn.last!.x, y: plot.minY)); ctx.closePath()
        ctx.setFillColor(lineCol.copy(alpha: 0.14)!); ctx.fillPath(); ctx.restoreGState()
        ctx.saveGState(); ctx.setStrokeColor(lineCol); ctx.setLineWidth(3.5); ctx.setLineCap(.round); ctx.setLineJoin(.round)
        ctx.beginPath(); ctx.move(to: drawn[0]); for p in drawn.dropFirst() { ctx.addLine(to: p) }; ctx.strokePath(); ctx.restoreGState()
    }
    if prog >= 0.999, let last = coords.last, let lastVal = points.last?.value {
        ctx.setFillColor(lineCol); ctx.fillEllipse(in: CGRect(x: last.x - 6, y: last.y - 6, width: 12, height: 12))
        let tagTxt = "\(unitPrefix)\(Int(round(lastVal)))\(unitSuffix)"
        let bw: CGFloat = max(78, CGFloat(tagTxt.count) * 11 + 22)
        let bx = min(rect.maxX - bw - 10, max(rect.minX + 10, last.x - bw * 0.5))
        let by = min(rect.maxY - 70, last.y + 14)
        fillRounded(ctx, CGRect(x: bx, y: by, width: bw, height: 30), radius: 8, fill: lineCol)
        _ = drawText(ctx, tagTxt, x: bx + bw * 0.5, y: by + 7, size: 17, fontName: fontImpact, color: paperCream, centered: true)
    }
    if let src = sourceText {
        _ = drawText(ctx, src, x: CGFloat(W) * 0.5, y: 14, size: 13.5, fontName: fontMonoRegular, color: inkMuted, centered: true)
    }
}

func drawQuadrantBoard(_ ctx: CGContext, title: String, xLow: String, xHigh: String, yLow: String, yHigh: String,
                       items: [(label: String, badge: String?, x: Double, y: Double, highlight: Bool)],
                       rect: CGRect, prog: Double) {
    drawPaperCard(ctx, rect, radius: 14, fill: paperCream, stroke: inkBlack, lw: 2.6, shadow: 12)
    let padL: CGFloat = 74, padR: CGFloat = 34, padB: CGFloat = 58, padT: CGFloat = 54
    let plot = CGRect(x: rect.minX + padL, y: rect.minY + padB, width: rect.width - padL - padR, height: rect.height - padB - padT)
    let midX = plot.midX, midY = plot.midY

    fillRounded(ctx, CGRect(x: midX + 2, y: midY + 2, width: plot.width / 2 - 2, height: plot.height / 2 - 2), radius: 8, fill: greenOk.copy(alpha: 0.14)!)
    fillRounded(ctx, CGRect(x: plot.minX, y: midY + 2, width: plot.width / 2 - 2, height: plot.height / 2 - 2), radius: 8, fill: yellowSticky.copy(alpha: 0.16)!)
    fillRounded(ctx, CGRect(x: midX + 2, y: plot.minY, width: plot.width / 2 - 2, height: plot.height / 2 - 2), radius: 8, fill: accentColor.copy(alpha: 0.12)!)
    fillRounded(ctx, CGRect(x: plot.minX, y: plot.minY, width: plot.width / 2 - 2, height: plot.height / 2 - 2), radius: 8, fill: redMarker.copy(alpha: 0.12)!)

    let axP = CGFloat(easeOut(clamp01(prog / 0.45)))
    ctx.saveGState(); ctx.setStrokeColor(inkBlack); ctx.setLineWidth(2.4)
    ctx.move(to: CGPoint(x: plot.minX, y: midY)); ctx.addLine(to: CGPoint(x: plot.minX + plot.width * axP, y: midY))
    ctx.move(to: CGPoint(x: midX, y: plot.minY)); ctx.addLine(to: CGPoint(x: midX, y: plot.minY + plot.height * axP))
    ctx.strokePath(); ctx.restoreGState()

    fillRounded(ctx, plot, radius: 8, fill: nil, stroke: paperEdge, lw: 1.6)
    _ = drawText(ctx, title, x: rect.midX, y: rect.maxY - 34, size: 15, fontName: fontMono, color: inkBlack, centered: true)
    _ = drawText(ctx, xLow, x: plot.minX + 90, y: rect.minY + 20, size: 13, fontName: fontMono, color: inkMuted, centered: true)
    _ = drawText(ctx, xHigh, x: plot.maxX - 95, y: rect.minY + 20, size: 13, fontName: fontMono, color: greenOk, centered: true)

    ctx.saveGState(); ctx.translateBy(x: rect.minX + 28, y: plot.maxY - 68); ctx.rotate(by: .pi / 2)
    _ = drawText(ctx, yHigh, x: 0, y: -6, size: 12, fontName: fontMono, color: greenOk, centered: true); ctx.restoreGState()
    ctx.saveGState(); ctx.translateBy(x: rect.minX + 28, y: plot.minY + 68); ctx.rotate(by: .pi / 2)
    _ = drawText(ctx, yLow, x: 0, y: -6, size: 12, fontName: fontMono, color: redMarker, centered: true); ctx.restoreGState()

    for (i, it) in items.enumerated() {
        let sp = easeBack(clamp01((prog - 0.28 - Double(i) * 0.14) / 0.40))
        guard sp > 0.01 else { continue }
        let px = plot.minX + CGFloat(max(0.08, min(0.92, it.x / 10.0))) * plot.width
        let py = plot.minY + CGFloat(max(0.10, min(0.90, it.y / 10.0))) * plot.height
        let sz: CGFloat = it.highlight ? 60 : 46
        ctx.saveGState()
        ctx.translateBy(x: px, y: py)
        ctx.scaleBy(x: 0.7 + 0.3 * CGFloat(sp), y: 0.7 + 0.3 * CGFloat(sp))
        if let bk = it.badge {
            drawBadgeLogo(ctx, key: bk, in: CGRect(x: -sz / 2, y: -sz / 2, width: sz, height: sz), bg: bgLight, border: it.highlight ? greenOk : paperEdge, pad: 6)
        } else {
            fillRounded(ctx, CGRect(x: -sz / 2, y: -sz / 2, width: sz, height: sz), radius: 10, fill: it.highlight ? greenOk : inkBlack)
        }
        fillRounded(ctx, CGRect(x: -44, y: -sz / 2 - 22, width: 88, height: 19), radius: 5, fill: it.highlight ? greenOk : inkBlack)
        _ = drawText(ctx, it.label, x: 0, y: -sz / 2 - 18, size: 12, fontName: fontMono, color: paperCream, centered: true)
        ctx.restoreGState()
    }
}

// =========================================================================
// PRINT TEXTURE & HALFTONE LAYER (APPLIED TO BACKGROUNDS & PROPS, NEVER TEXT)
// =========================================================================
let druckTestOn = envMap["DRUCK_TEST"] != "0"

let printTextureAlpha: CGImage = {
    let c = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb,
                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    c.saveGState(); c.translateBy(x: CGFloat(W) / 2, y: CGFloat(H) / 2); c.rotate(by: .pi / 4)
    c.setFillColor(col(90, 74, 58, 0.08))
    let ext = CGFloat(max(W, H)); var yy = -ext
    while yy < ext { var xx = -ext; while xx < ext { c.fillEllipse(in: CGRect(x: xx, y: yy, width: 2.0, height: 2.0)); xx += 6 }; yy += 6 }
    c.restoreGState()
    var s: UInt64 = 90210
    for _ in 0..<50000 {
        s = s &* 6364136223846793005 &+ 1442695040888963407; let x = CGFloat(Double((s >> 33) & 0xFFFFFF) / Double(0x1000000)) * CGFloat(W)
        s = s &* 6364136223846793005 &+ 1442695040888963407; let y = CGFloat(Double((s >> 33) & 0xFFFFFF) / Double(0x1000000)) * CGFloat(H)
        s = s &* 6364136223846793005 &+ 1442695040888963407
        let a = 0.04 + Double((s >> 40) & 7) * 0.015, sz = 0.8 + CGFloat((s >> 44) & 3) * 0.4
        c.setFillColor(col(70, 52, 38, CGFloat(a))); c.fill(CGRect(x: x, y: y, width: sz, height: sz))
    }
    return c.makeImage()!
}()

func drawPrintBackground(_ ctx: CGContext) {
    ctx.draw(bgFlat, in: CGRect(x: 0, y: 0, width: W, height: H))
    if druckTestOn { ctx.draw(printTextureAlpha, in: CGRect(x: 0, y: 0, width: W, height: H)) }
}

func printLayer(_ ctx: CGContext, _ body: () -> Void) {
    guard druckTestOn else { body(); return }
    ctx.beginTransparencyLayer(auxiliaryInfo: nil)
    body()
    ctx.saveGState()
    ctx.concatenate(ctx.ctm.inverted())
    ctx.setBlendMode(.sourceAtop)
    ctx.draw(printTextureAlpha, in: CGRect(x: 0, y: 0, width: W, height: H))
    ctx.restoreGState()
    ctx.endTransparencyLayer()
}

// =========================================================================
// CLEAN VECTOR FLAGS
// =========================================================================
func flagAspect(_ country: String) -> CGFloat {
    switch country.uppercased() {
    case "DK": return 37.0 / 28.0
    case "US": return 1.9
    case "CH": return 1.0
    case "DE": return 5.0 / 3.0
    case "GB", "CA": return 2.0
    default: return 1.5
    }
}

@discardableResult
func drawFlag(_ ctx: CGContext, country: String, rect: CGRect, border: CGColor = inkBlack) -> CGRect {
    let h = rect.height, w = h * flagAspect(country)
    let r = CGRect(x: rect.minX, y: rect.minY, width: w, height: h)
    ctx.saveGState(); ctx.clip(to: r)
    let white = col(255, 255, 255)
    func f(_ c: CGColor, _ rr: CGRect) { ctx.setFillColor(c); ctx.fill(rr) }
    switch country.uppercased() {
    case "DE":
        f(col(255, 206, 0), CGRect(x: r.minX, y: r.minY, width: w, height: h / 3))
        f(col(221, 0, 0), CGRect(x: r.minX, y: r.minY + h / 3, width: w, height: h / 3))
        f(col(0, 0, 0), CGRect(x: r.minX, y: r.minY + 2 * h / 3, width: w, height: h / 3 + 0.5))
    case "CH":
        f(col(218, 41, 28), r)
        let a = h * 0.6, b = h * 0.2
        f(white, CGRect(x: r.midX - b / 2, y: r.midY - a / 2, width: b, height: a))
        f(white, CGRect(x: r.midX - a / 2, y: r.midY - b / 2, width: a, height: b))
    case "FR", "IT":
        let fr = country.uppercased() == "FR"
        f(fr ? col(0, 35, 149) : col(0, 146, 70), CGRect(x: r.minX, y: r.minY, width: w / 3, height: h))
        f(white, CGRect(x: r.minX + w / 3, y: r.minY, width: w / 3, height: h))
        f(fr ? col(237, 41, 57) : col(206, 43, 55), CGRect(x: r.minX + 2 * w / 3, y: r.minY, width: w / 3 + 0.5, height: h))
    case "US":
        for i in 0..<13 {
            f(i % 2 == 0 ? col(178, 34, 52) : white, CGRect(x: r.minX, y: r.maxY - CGFloat(i + 1) * h / 13, width: w, height: h / 13 + 0.5))
        }
        f(col(60, 59, 110), CGRect(x: r.minX, y: r.maxY - h * 7 / 13, width: w * 0.4, height: h * 7 / 13))
    default:
        f(paperEdge, r)
    }
    ctx.restoreGState()
    ctx.saveGState(); ctx.setStrokeColor(border); ctx.setLineWidth(1.4); ctx.stroke(r.insetBy(dx: 0.7, dy: 0.7)); ctx.restoreGState()
    return r
}
