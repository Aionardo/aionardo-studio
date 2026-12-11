import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

// =========================================================================
// Generic Pose Accent Color-Lock Tool
// Locks pixels near a source accent color to an exact target #RRGGBB sRGB value.
// Usage:
//   swift color_lock_poses.swift <poses_dir> --hex #D97757 [--tol 52]
// =========================================================================

var dir = "."
var targetHex = ""
var tolerance = 48

var i = 1
while i < CommandLine.arguments.count {
    let arg = CommandLine.arguments[i]
    if arg == "--hex", i + 1 < CommandLine.arguments.count {
        targetHex = CommandLine.arguments[i + 1]
        i += 2
    } else if arg == "--tol", i + 1 < CommandLine.arguments.count {
        tolerance = Int(CommandLine.arguments[i + 1]) ?? 48
        i += 2
    } else {
        dir = arg
        i += 1
    }
}

func parseHex(_ s: String) -> (Int, Int, Int)? {
    var h = s.trimmingCharacters(in: .whitespacesAndNewlines)
    if h.hasPrefix("#") { h.removeFirst() }
    guard h.count == 6, let v = UInt32(h, radix: 16) else { return nil }
    return (Int((v >> 16) & 255), Int((v >> 8) & 255), Int(v & 255))
}

guard let (tr, tg, tb) = parseHex(targetHex) else {
    print("Usage: swift color_lock_poses.swift <poses_dir> --hex #RRGGBB [--tol 48]")
    exit(1)
}

let srgb = CGColorSpace(name: CGColorSpace.sRGB)!
let fm = FileManager.default
let files = (try? fm.contentsOfDirectory(atPath: dir))?.filter { $0.hasSuffix(".png") }.sorted() ?? []

for f in files {
    let path = "\(dir)/\(f)"
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { continue }
    let w = img.width, h = img.height
    var buf = [UInt8](repeating: 0, count: w * h * 4)
    guard let ctx = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { continue }
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))

    var locked = 0
    for idx in stride(from: 0, to: buf.count, by: 4) {
        let a = Int(buf[idx + 3])
        if a < 40 { continue }
        let r = Int(buf[idx]) * 255 / max(1, a)
        let g = Int(buf[idx + 1]) * 255 / max(1, a)
        let b = Int(buf[idx + 2]) * 255 / max(1, a)
        let dist = abs(r - tr) + abs(g - tg) + abs(b - tb)
        if dist <= tolerance * 2 {
            buf[idx]     = UInt8(clamping: (tr * a) / 255)
            buf[idx + 1] = UInt8(clamping: (tg * a) / 255)
            buf[idx + 2] = UInt8(clamping: (tb * a) / 255)
            locked += 1
        }
    }

    if let outImg = ctx.makeImage(),
       let dst = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL, UTType.png.identifier as CFString, 1, nil) {
        CGImageDestinationAddImage(dst, outImg, nil)
        CGImageDestinationFinalize(dst)
    }
    print(String(format: "COLOR-LOCK OK: %-28s | locked %d px -> #%02X%02X%02X", f, locked, tr, tg, tb))
}
