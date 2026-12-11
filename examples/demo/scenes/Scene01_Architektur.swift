import Foundation
import CoreGraphics

func renderScene01_Architektur(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {
    drawPrintBackground(ctx)

    let pts: [(label: String, value: Double)] = [
        ("Setup", 15),
        ("Engine", 42),
        ("Audio", 68),
        ("QA-Gate", 88),
        ("Release", 100)
    ]
    drawLineChart(
        ctx,
        title: "MODULARE PIPELINE · FORTSCHRITT",
        points: pts,
        rect: CGRect(x: 84, y: 120, width: 730, height: 470),
        prog: clamp01((t - 0.35) / 2.2),
        unitSuffix: " %",
        lineCol: accentColor,
        sourceText: "Demo-Theme (themes/demo/theme.json)"
    )

    if t > 2.4 {
        drawRubberStamp(ctx, text: "MIT CODE", center: CGPoint(x: 660, y: 240), angle: -0.09, prog: (t - 2.4) / 0.35)
    }

    drawCharacterPose(ctx, pose: "nachdenklich", cx: 1040, bottomY: 42, height: 480, globalT: globalT, beatT: t)
}
