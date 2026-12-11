import Foundation
import CoreGraphics

func renderScene00_Intro(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {
    drawPrintBackground(ctx)

    let cardProg = easeOut(clamp01(t / 0.45))
    ctx.saveGState()
    ctx.setAlpha(CGFloat(cardProg))
    drawPaperCard(ctx, CGRect(x: 84, y: 184, width: 730, height: 340), radius: 14, fill: paperCream, stroke: inkBlack, lw: 2.4, shadow: 12)
    drawAccentBurst(ctx, x: 158, y: 454, scale: CGFloat(easeBack(t / 0.45)), globalT: globalT)
    _ = drawText(ctx, "OPEN-SOURCE DEMO", x: 204, y: 444, size: 17, fontName: fontMono, color: accentColor)
    let w = drawText(ctx, "Technik teilen.", x: 132, y: 348, size: 54, fontName: fontDisplay, color: inkBlack)
    drawRedUnderline(ctx, x0: 132, x1: 132 + w, y: 332, prog: (t - 0.65) / 0.6)
    _ = drawText(ctx, "Stil bleibt privat.", x: 132, y: 262, size: 42, fontName: fontDisplay, color: accentColor)
    ctx.restoreGState()

    drawRegalProp(ctx, name: "notebook", in: CGRect(x: 684, y: 222, width: 96, height: 96))
    let pose = t < 2.2 ? "standard" : "zeigen"
    drawCharacterPose(ctx, pose: pose, cx: 1030, bottomY: 42, height: 540, globalT: globalT, beatT: t)
}
