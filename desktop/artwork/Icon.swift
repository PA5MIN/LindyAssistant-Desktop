import AppKit

let output = URL(fileURLWithPath: CommandLine.arguments[1])
let dest = output.deletingLastPathComponent().appendingPathComponent("Lindy.iconset")
try FileManager.default.createDirectory(at: dest, withIntermediateDirectories: true)

func rgb(_ value: Int, _ a: CGFloat = 1) -> NSColor {
    NSColor(srgbRed: CGFloat((value >> 16) & 255) / 255, green: CGFloat((value >> 8) & 255) / 255,
            blue: CGFloat(value & 255) / 255, alpha: a)
}

func glow(_ x: CGFloat, _ y: CGFloat, _ radius: CGFloat, _ color: Int, _ alpha: CGFloat) {
    let c = NSPoint(x: x, y: y)
    NSGradient(colors: [rgb(color, alpha), rgb(color, 0)])!.draw(fromCenter: c, radius: 0,
                                    toCenter: c, radius: radius, options: [])
}

func star(_ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ primary: Bool = false) {
    NSGraphicsContext.saveGraphicsState()
    let t = NSAffineTransform()
    t.translateX(by: x, yBy: y)
    t.scale(by: size)
    t.concat()
    let star = NSBezierPath()
    star.move(to: .init(x: 0, y: 1))
    for i in 0..<4 {
        func point(_ x: CGFloat, _ y: CGFloat) -> NSPoint {
            let s = [0.0,1,0,-1][i], c = [1.0,0,-1,0][i]
            return NSPoint(x: x*c + y*s, y: y*c - x*s)
        }
        star.curve(to: point(1, 0), controlPoint1: point(0.145, 0.26), controlPoint2: point(0.26, 0.145))
    }
    star.close()
    if primary {
        NSGradient(colors: [rgb(0xEF9347), rgb(0xFFCA73), rgb(0xFFF3D1), rgb(0xFFFEF4)])!.draw(in: star, angle: 63)
    } else {
        rgb(0xFFE7A9).setFill()
        star.fill()
    }
    NSGraphicsContext.restoreGraphicsState()
}

func render(_ pixels: Int) -> Data {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
                                  bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                  colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    let context = NSGraphicsContext(bitmapImageRep: bitmap)!
    NSGraphicsContext.current = context
    context.cgContext.scaleBy(x: CGFloat(pixels) / 1024, y: CGFloat(pixels) / 1024)
    let tile = NSBezierPath(roundedRect: NSRect(x: 98, y: 98, width: 828, height: 828), xRadius: 185, yRadius: 185)
    let shadow = NSShadow()
    shadow.shadowOffset = NSSize(width: 0, height: -14)
    shadow.shadowBlurRadius = 22
    shadow.shadowColor = rgb(0x080911, 0.42)
    NSGraphicsContext.saveGraphicsState()
    shadow.set()
    rgb(0x121621).setFill()
    tile.fill()
    NSGraphicsContext.restoreGraphicsState()
    NSGradient(colors: [rgb(0x0B0E17), rgb(0x151927), rgb(0x212C46)])!.draw(in: tile, angle: 77)
    rgb(0xA1B0CC, 0.42).setStroke()
    tile.lineWidth = 4
    tile.stroke()
    tile.addClip()
    glow(520, 500, 365, 0xEF8B35, 0.27)
    glow(411, 659, 355, 0xF7BC78, 0.12)
    let orbit = NSBezierPath()
    orbit.appendOval(in: NSRect(x: 242, y: 242, width: 540, height: 540))
    orbit.lineWidth = pixels <= 32 ? 30 : 13
    rgb(0xF9B767, 0.78).setStroke()
    orbit.stroke()
    NSGraphicsContext.saveGraphicsState()
    let transform = NSAffineTransform()
    transform.translateX(by: 512, yBy: 512)
    transform.rotate(byDegrees: 34)
    transform.concat()
    let ring = NSBezierPath(ovalIn: .init(x: -400, y: -140, width: 800, height: 280))
    ring.lineWidth = pixels <= 32 ? 40 : 23
    rgb(0xFFD485).setStroke()
    ring.stroke()
    NSGraphicsContext.restoreGraphicsState()
    glow(512, 512, 220, 0xF6AE53, 0.5)
    star(512, 512, 308, true)
    for (x,y,r) in [(335,716,32), (707,323,24), (822,514,10), (208,579,8)] {
        glow(CGFloat(x),CGFloat(y),75,0xFFCB60,0.38)
        let point = NSBezierPath(ovalIn: .init(x: x-r, y: y-r, width: 2*r, height: 2*r))
        rgb(0xFFDF91).setFill()
        point.fill()
    }
    star(259, 758, 53)
    star(770, 268, 47)
    NSGraphicsContext.restoreGraphicsState()
    return bitmap.representation(using: .png, properties: [:])!
}

for n in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let suffix = scale == 1 ? "" : "@2x"
        let file = dest.appendingPathComponent("icon_\(n)x\(n)\(suffix).png")
        try render(n * scale).write(to: file)
    }
}
let iconutil = Process()
iconutil.executableURL = URL(fileURLWithPath: "/usr/bin/iconutil")
iconutil.arguments = ["-c", "icns", "-o", output.path, dest.path]
try iconutil.run()
iconutil.waitUntilExit()
if iconutil.terminationStatus != 0 { exit(1) }
try FileManager.default.removeItem(at: dest)
