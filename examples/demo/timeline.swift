import Foundation
import CoreGraphics

func jobChapters() -> [Chapter] {
    return [
        Chapter(start: 0.0, end: 5.0, title: "KAPITEL 1/2 · SYSTEM", transitionOut: "whip_left"),
        Chapter(start: 5.0, end: 10.0, title: "KAPITEL 2/2 · TRENNUNG", transitionOut: "whip_left")
    ]
}

func jobWhooshEvents() -> [StampEvent] { [] }
func jobStampEvents() -> [StampEvent] { [StampEvent(time: 7.4, vol: 0.32)] }

func renderJobChapter(_ ctx: CGContext, idx: Int, localT: Double, chDur: Double, globalT: Double, amp: Double) {
    switch idx {
    case 0: renderScene00_Intro(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)
    default: renderScene01_Architektur(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)
    }
}
