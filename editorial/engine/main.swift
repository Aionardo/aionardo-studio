import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

// =========================================================================
// EDITORIAL CORE ENGINE — CLI RUNNER (PER-SCENE CACHE & ZERO RE-RENDER)
// Modes:
//   --scene <idx> <out.mp4> [preview.png]   Render ONLY 1 scene + 2x2 preview
//   --frame <sec> <out.png>                 Render 1 single frame (~0.15s)
//   --sfx   <out.wav>                       Mix/synthesize SFX WAV track
//   --info                                  Print chapter count & frame ranges
// =========================================================================

let args = CommandLine.arguments
let jobDir = ProcessInfo.processInfo.environment["EDITORIAL_JOB_DIR"] ?? "."
let ampBinPath = "\(jobDir)/cache/amp_24fps.bin"

let ampData: Data = (try? Data(contentsOf: URL(fileURLWithPath: ampBinPath))) ?? Data()
let chapters = jobChapters()
let totalDuration: Double = {
    if !ampData.isEmpty { return Double(ampData.count) / Double(fps) }
    return chapters.last?.end ?? 10.0
}()
let totalFrames = max(1, Int(round(totalDuration * Double(fps))))
let transDur = 0.55

func resolveFfmpegPath() -> String {
    if let env = ProcessInfo.processInfo.environment["EDITORIAL_FFMPEG"], FileManager.default.isExecutableFile(atPath: env) {
        return env
    }
    for cand in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"] {
        if FileManager.default.isExecutableFile(atPath: cand) { return cand }
    }
    return "ffmpeg"
}

func voiceAmpAt(_ frame: Int) -> Double {
    guard frame >= 0 && frame < ampData.count else { return 0.0 }
    return Double(ampData[frame]) / 255.0
}

func chapterFrameRange(_ idx: Int) -> (Int, Int) {
    let ch = chapters[idx]
    let f0 = Int(round(ch.start * Double(fps)))
    let f1 = (idx == chapters.count - 1) ? totalFrames : Int(round(ch.end * Double(fps)))
    return (f0, max(f0 + 1, f1))
}

func renderFrameAt(_ ctx: CGContext, frame f: Int, forcedChIdx: Int? = nil) {
    let globalT = Double(f) / Double(fps)
    let amp = voiceAmpAt(f)
    var curChIdx = forcedChIdx ?? 0
    if forcedChIdx == nil {
        for i in 0..<chapters.count {
            let (f0, f1) = chapterFrameRange(i)
            if f >= f0 && f < f1 { curChIdx = i; break }
            if i == chapters.count - 1 { curChIdx = i }
        }
    }
    let ch = chapters[curChIdx]
    let localT = max(0.0, globalT - ch.start)
    let chDur = max(1.0, ch.end - ch.start)

    if curChIdx > 0 && localT < transDur {
        let prevCh = chapters[curChIdx - 1]
        let prevDur = max(1.0, prevCh.end - prevCh.start)
        let u = easeInOut(localT / transDur)
        let tType = prevCh.transitionOut
        ctx.draw(bgPlain, in: CGRect(x: 0, y: 0, width: W, height: H))

        let center = CGPoint(x: CGFloat(W) * 0.5, y: CGFloat(H) * 0.5)
        if tType == "whip_left" {
            // Pure slide without zoom dip so character size stays strictly constant.
            ctx.saveGState(); applyCamera(ctx, focus: center, zoom: 1.0, panX: CGFloat(-u * Double(W)))
            renderJobChapter(ctx, idx: curChIdx - 1, localT: prevDur - 0.01, chDur: prevDur, globalT: globalT, amp: amp); ctx.restoreGState()
            ctx.saveGState(); applyCamera(ctx, focus: center, zoom: 1.0, panX: CGFloat((1.0 - u) * Double(W)))
            renderJobChapter(ctx, idx: curChIdx, localT: localT, chDur: chDur, globalT: globalT, amp: amp); ctx.restoreGState()
        } else if tType == "pan_up" {
            ctx.saveGState(); applyCamera(ctx, focus: center, zoom: 1.0, panY: CGFloat(u * Double(H)))
            renderJobChapter(ctx, idx: curChIdx - 1, localT: prevDur - 0.01, chDur: prevDur, globalT: globalT, amp: amp); ctx.restoreGState()
            ctx.saveGState(); applyCamera(ctx, focus: center, zoom: 1.0, panY: CGFloat(-(1.0 - u) * Double(H)))
            renderJobChapter(ctx, idx: curChIdx, localT: localT, chDur: chDur, globalT: globalT, amp: amp); ctx.restoreGState()
        } else if tType == "zoom_portal" {
            if u < 0.45 {
                let pOut = u / 0.45
                ctx.saveGState(); applyCamera(ctx, focus: center, zoom: CGFloat(1.0 + easeIn(pOut) * 2.8)); ctx.setAlpha(CGFloat(1.0 - pOut))
                renderJobChapter(ctx, idx: curChIdx - 1, localT: prevDur - 0.01, chDur: prevDur, globalT: globalT, amp: amp); ctx.restoreGState()
            }
            ctx.saveGState(); let pIn = clamp01((u - 0.15) / 0.85)
            applyCamera(ctx, focus: center, zoom: CGFloat(lerp(0.75, 1.0, easeOut(pIn)))); ctx.setAlpha(CGFloat(easeOut(pIn)))
            renderJobChapter(ctx, idx: curChIdx, localT: localT, chDur: chDur, globalT: globalT, amp: amp); ctx.restoreGState()
        } else {
            ctx.saveGState(); applyCamera(ctx, focus: center, zoom: CGFloat(lerp(1.30, 1.0, easeOut(u)))); ctx.setAlpha(CGFloat(easeOut(u)))
            renderJobChapter(ctx, idx: curChIdx, localT: localT, chDur: chDur, globalT: globalT, amp: amp); ctx.restoreGState()
        }
    } else {
        renderJobChapter(ctx, idx: curChIdx, localT: localT, chDur: chDur, globalT: globalT, amp: amp)
    }

    drawChapterChrome(ctx, chapterNum: curChIdx + 1, totalChapters: chapters.count, chapterTitle: ch.title, globalProgress: globalT / totalDuration)
}

func savePNG(_ img: CGImage, to path: String) {
    let dst = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dst, img, nil)
    CGImageDestinationFinalize(dst)
}

func writeSFX(to outPath: String) {
    let sr = 48000
    let nSamples = Int(totalDuration * Double(sr))
    var mix = [Double](repeating: 0.0, count: nSamples)
    var sfxSeed: UInt64 = 777
    var wavCache: [String: [Double]] = [:]

    func loadSfxWav(_ name: String) -> [Double]? {
        if let cached = wavCache[name] { return cached }
        let path = "\(sfxDir)/\(name).wav"
        guard let data = try? Data(contentsOf: URL(fileURLWithPath: path)), data.count > 44 else { return nil }
        var pos = 12
        var dataOffset = 44
        var dataLen = data.count - 44
        while pos + 8 <= data.count {
            let tag = String(bytes: data[pos..<(pos + 4)], encoding: .ascii) ?? ""
            let sz = Int(UInt32(data[pos + 4]) | (UInt32(data[pos + 5]) << 8) | (UInt32(data[pos + 6]) << 16) | (UInt32(data[pos + 7]) << 24))
            if tag == "data" {
                dataOffset = pos + 8
                dataLen = min(sz, data.count - dataOffset)
                break
            }
            pos += 8 + sz + (sz % 2)
        }
        let count = dataLen / 2
        var out = [Double](repeating: 0.0, count: count)
        data.withUnsafeBytes { raw in
            let ptr = raw.baseAddress!.advanced(by: dataOffset).assumingMemoryBound(to: Int16.self)
            for i in 0..<count { out[i] = Double(Int16(littleEndian: ptr[i])) / 32768.0 }
        }
        wavCache[name] = out
        return out
    }

    @discardableResult
    func mixWav(_ name: String, at sec: Double, vol: Double) -> Bool {
        guard let buf = loadSfxWav(name) else { return false }
        let s0 = max(0, Int(sec * Double(sr)))
        for i in 0..<buf.count {
            let idx = s0 + i; if idx >= nSamples { break }
            mix[idx] += buf[i] * vol
        }
        return true
    }

    func addWhoosh(at sec: Double, dur: Double = 0.42, vol: Double = 0.20) {
        if mixWav("whoosh", at: sec, vol: vol) { return }
        let startIdx = max(0, Int(sec * Double(sr))), len = Int(dur * Double(sr))
        var lp: Double = 0.0
        for i in 0..<len {
            let idx = startIdx + i; if idx >= nSamples { break }
            let u = Double(i) / Double(len)
            let env = sin(u * .pi) * pow(sin(u * .pi), 0.5)
            sfxSeed = sfxSeed &* 6364136223846793005 &+ 1442695040888963407
            let noise = Double(Int64(bitPattern: sfxSeed) >> 40) / 8388608.0
            lp += (0.05 + sin(u * .pi) * 0.20) * (noise - lp)
            let tone = sin(2.0 * .pi * (145.0 + sin(u * .pi) * 250.0) * Double(i) / Double(sr)) * 0.16
            mix[idx] += (lp * 0.84 + tone) * env * vol
        }
    }

    func addStampThud(at sec: Double, vol: Double = 0.30) {
        if mixWav("stamp", at: sec, vol: vol) { return }
        let startIdx = max(0, Int(sec * Double(sr))), len = Int(0.18 * Double(sr))
        for i in 0..<len {
            let idx = startIdx + i; if idx >= nSamples { break }
            let u = Double(i) / Double(len)
            let env = exp(-u * 14.0), f = 140.0 * exp(-u * 4.5) + 42.0
            mix[idx] += sin(2.0 * .pi * f * Double(i) / Double(sr)) * env * vol
        }
    }

    func addSubBass(at sec: Double, vol: Double = 0.44) {
        if mixWav("sub_bass", at: sec, vol: vol) { return }
        let startIdx = max(0, Int(sec * Double(sr))), len = Int(0.55 * Double(sr))
        var ph = 0.0
        for i in 0..<len {
            let idx = startIdx + i; if idx >= nSamples { break }
            let t = Double(i) / Double(sr)
            let f = 46.0 + 40.0 * exp(-t * 11.0)
            ph += 2.0 * .pi * f / Double(sr)
            let env = exp(-t * 5.2) * min(1.0, t / 0.012)
            mix[idx] += (sin(ph) + 0.22 * sin(2.0 * ph) * exp(-t * 9.0)) * env * vol
        }
    }

    for i in 1..<chapters.count {
        let tCut = max(0.0, chapters[i].start - 0.05)
        addSubBass(at: tCut, vol: 0.44)
        addWhoosh(at: tCut, dur: 0.45, vol: 0.22)
    }
    for ev in jobWhooshEvents() { addWhoosh(at: ev.time, dur: 0.60, vol: ev.vol * 0.85) }
    for ev in jobStampEvents() { addStampThud(at: ev.time, vol: ev.vol) }

    func add(_ startSec: Double, _ dur: Double, _ f: (Double, Double) -> Double) {
        let s0 = max(0, Int(startSec * Double(sr))), len = Int(dur * Double(sr))
        for i in 0..<len {
            let idx = s0 + i; if idx >= nSamples { break }
            mix[idx] += f(Double(i) / Double(len), Double(i) / Double(sr))
        }
    }

    func voice(_ u: Double, _ t: Double, f0: Double, formants: [(Double, Double)]) -> Double {
        var s = 0.0
        for h in 1...14 {
            let fh = f0 * Double(h)
            var g = 0.0
            for (fc, bw) in formants { g += exp(-pow((fh - fc) / bw, 2)) }
            s += g / Double(h).squareRoot() * sin(2 * .pi * fh * t)
        }
        return s * 0.35
    }

    if let d = FileManager.default.contents(atPath: "\(jobDir)/sounds.json"),
       let arr = try? JSONSerialization.jsonObject(with: d) as? [[String: Any]] {
        for e in arr {
            guard let t = e["t"] as? Double, let kind = e["kind"] as? String else { continue }
            let vol = (e["vol"] as? Double) ?? 0.30
            switch kind {
            case "paper", "marker", "click", "coin", "sub_bass", "stamp", "whoosh":
                _ = mixWav(kind, at: t, vol: vol)
            case "boing":
                var ph = 0.0
                add(t, 0.42) { u, _ in let f = 160 + 420 * (1 - exp(-u * 9)) + 40 * sin(u * 60) * exp(-u * 4); ph += 2 * .pi * f / Double(sr); return sin(ph) * exp(-u * 4.5) * vol }
            case "bloop":
                var ph = 0.0
                add(t, 0.14) { u, _ in let f = 280 + 620 * u * u; ph += 2 * .pi * f / Double(sr); return sin(ph) * sin(u * .pi) * vol }
            case "pop":
                add(t, 0.06) { u, tt in sin(2 * .pi * 900 * tt) * exp(-u * 18) * vol }
            case "hm":
                add(t, 0.38) { u, tt in voice(u, tt, f0: 150 - 18 * u, formants: [(250, 90), (1000, 160)]) * min(1, u * 12) * pow(1 - u, 0.8) * vol }
            case "hoo":
                add(t, 0.26) { u, tt in voice(u, tt, f0: 300 + 140 * u, formants: [(330, 110), (800, 160)]) * sin(u * .pi) * vol }
            default:
                break
            }
        }
    }

    var pcm = [Int16](repeating: 0, count: nSamples)
    for i in 0..<nSamples {
        let s = tanh(mix[i]) * 32767.0
        pcm[i] = Int16(max(-32767.0, min(32767.0, s)))
    }

    var wav = Data()
    func u32(_ v: UInt32) { var x = v.littleEndian; wav.append(Data(bytes: &x, count: 4)) }
    func u16(_ v: UInt16) { var x = v.littleEndian; wav.append(Data(bytes: &x, count: 2)) }
    wav.append("RIFF".data(using: .ascii)!); u32(UInt32(36 + nSamples * 2)); wav.append("WAVE".data(using: .ascii)!)
    wav.append("fmt ".data(using: .ascii)!); u32(16); u16(1); u16(1); u32(UInt32(sr)); u32(UInt32(sr * 2)); u16(2); u16(16)
    wav.append("data".data(using: .ascii)!); u32(UInt32(nSamples * 2))
    pcm.withUnsafeBytes { wav.append($0.bindMemory(to: UInt8.self)) }
    try! wav.write(to: URL(fileURLWithPath: outPath))
}

guard args.count >= 2 else {
    print("Usage: EditorialBin --info | --frame <sec> <out.png> | --scene <idx> <out.mp4> [preview.png] | --sfx <out.wav>")
    exit(1)
}

switch args[1] {
case "--info":
    print("COUNT=\(chapters.count)")
    for i in 0..<chapters.count {
        let (f0, f1) = chapterFrameRange(i)
        print(String(format: "%02d|%.2f|%.2f|%d|%d|%@", i, chapters[i].start, chapters[i].end, f0, f1, chapters[i].title))
    }

case "--sfx":
    let outWav = args[2]
    writeSFX(to: outWav)
    print("SFX OK: \(outWav)")

case "--frame":
    let sec = Double(args[2]) ?? 0.0
    let outPng = args[3]
    let f = max(0, min(totalFrames - 1, Int(round(sec * Double(fps)))))
    let bufSize = W * H * 4
    let rawBuf = UnsafeMutablePointer<UInt8>.allocate(capacity: bufSize); defer { rawBuf.deallocate() }
    let ctx = CGContext(data: rawBuf, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    renderFrameAt(ctx, frame: f)
    if let img = ctx.makeImage() { savePNG(img, to: outPng) }
    print("FRAME OK: \(outPng)")

case "--scene":
    guard let idx = Int(args[2]), idx >= 0 && idx < chapters.count else {
        print("Invalid scene index"); exit(1)
    }
    let outMp4 = args[3]
    let previewPath = args.count >= 5 ? args[4] : nil
    let (f0, f1) = chapterFrameRange(idx)
    let count = f1 - f0

    let proc = Process()
    proc.executableURL = URL(fileURLWithPath: resolveFfmpegPath())
    proc.arguments = [
        "-nostdin", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
        "-s", "\(W)x\(H)", "-r", "\(fps)", "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-g", "\(fps)", "-video_track_timescale", "12288",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        outMp4
    ]
    let pipe = Pipe()
    proc.standardInput = pipe
    proc.standardOutput = FileHandle.nullDevice
    proc.standardError = FileHandle.nullDevice
    try! proc.run()
    let writer = pipe.fileHandleForWriting

    let bufSize = W * H * 4
    let rawBuf = UnsafeMutablePointer<UInt8>.allocate(capacity: bufSize); defer { rawBuf.deallocate() }
    let ctx = CGContext(data: rawBuf, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!

    let pFrames: [Int] = [
        f0 + Int(Double(count) * 0.15),
        f0 + Int(Double(count) * 0.45),
        f0 + Int(Double(count) * 0.72),
        f0 + Int(Double(count) * 0.92)
    ]
    var pImgs: [CGImage] = []

    for f in f0..<f1 {
        renderFrameAt(ctx, frame: f, forcedChIdx: idx)
        if previewPath != nil && pFrames.contains(f), let img = ctx.makeImage() {
            pImgs.append(img)
        }
        writer.write(Data(bytesNoCopy: rawBuf, count: bufSize, deallocator: .none))
    }
    writer.closeFile()
    proc.waitUntilExit()

    if let pPath = previewPath, !pImgs.isEmpty {
        let tw = 480, th = 270
        let gridCtx = CGContext(data: nil, width: tw * 2, height: th * 2, bitsPerComponent: 8, bytesPerRow: tw * 2 * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        let slots = [(0, th), (tw, th), (0, 0), (tw, 0)]
        for (i, im) in pImgs.prefix(4).enumerated() {
            gridCtx.draw(im, in: CGRect(x: slots[i].0, y: slots[i].1, width: tw, height: th))
        }
        if let gridImg = gridCtx.makeImage() { savePNG(gridImg, to: pPath) }
    }
    print(String(format: "SCENE %02d OK (%d frames -> %@)", idx, count, outMp4))

default:
    print("Unknown mode: \(args[1])"); exit(1)
}
