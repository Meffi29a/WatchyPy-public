import UIKit

/// Macht aus einem Foto das Bild für die Uhr: 200 × 200 Punkte, schwarz/weiß, 1 Bit pro Punkt.
/// Format wie der Bildspeicher der Uhr: Zeile für Zeile, das höchste Bit ganz links, 1 = weiß (5000 Byte).
enum WatchImage {
    static let side = 200
    static let byteCount = side * side / 8

    /// Große Fotos verkleinern (die Drehung des Fotos wird dabei gleich eingerechnet).
    static func shrunk(_ image: UIImage, maxSide: CGFloat) -> UIImage {
        let longest = max(image.size.width, image.size.height)
        let k = min(1, maxSide / longest)
        let size = CGSize(width: image.size.width * k, height: image.size.height * k)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        return UIGraphicsImageRenderer(size: size, format: format).image { _ in image.draw(in: CGRect(origin: .zero, size: size)) }
    }

    /// Vergrößerung, bei der das Foto das Quadrat ganz ausfüllt (1 = ganzes Foto sichtbar, mit Rändern).
    static func fillZoom(_ image: UIImage) -> CGFloat {
        let w = image.size.width, h = image.size.height
        return w > 0 && h > 0 ? max(w / h, h / w) : 1
    }

    /// Foto auf 200 × 200 bringen und in Graustufen umrechnen (0 = schwarz, 255 = weiß).
    /// zoom: 1 = das ganze Foto passt ins Quadrat (weiße Ränder), größer = näher dran.
    /// pan: Verschiebung als Bruchteil der Bildbreite. invert: hell und dunkel tauschen.
    static func gray(from image: UIImage, zoom: CGFloat, pan: CGSize, brightness: Double, invert: Bool) -> [UInt8] {
        let size = CGSize(width: side, height: side)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        format.opaque = true
        let scaled = UIGraphicsImageRenderer(size: size, format: format).image { ctx in
            UIColor.white.setFill()
            ctx.fill(CGRect(origin: .zero, size: size))
            let w = image.size.width, h = image.size.height
            guard w > 0, h > 0 else { return }
            let k = min(size.width / w, size.height / h) * zoom
            image.draw(in: CGRect(x: (size.width - w * k) / 2 + pan.width * size.width,
                                  y: (size.height - h * k) / 2 + pan.height * size.height, width: w * k, height: h * k))
        }
        var px = [UInt8](repeating: 255, count: side * side)
        px.withUnsafeMutableBytes { buf in
            guard let cg = scaled.cgImage,
                  let c = CGContext(data: buf.baseAddress, width: side, height: side, bitsPerComponent: 8, bytesPerRow: side,
                                    space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return }
            c.draw(cg, in: CGRect(x: 0, y: 0, width: side, height: side))
        }
        let shift = brightness * 255
        return px.map {
            let v = UInt8(max(0, min(255, Double($0) + shift)))
            return invert ? 255 - v : v
        }
    }

    /// Schwarz/weiß machen. dither: Floyd-Steinberg (verteilt den Fehler auf die Nachbarn, wirkt wie Graustufen);
    /// sonst harte Schwelle bei 50 %.
    static func bits(from gray: [UInt8], dither: Bool) -> Data {
        var g = gray.map { Float($0) }
        var out = Data(count: byteCount)
        func add(_ x: Int, _ y: Int, _ e: Float) {
            if x >= 0, x < side, y < side { g[y * side + x] += e }
        }
        for y in 0..<side {
            for x in 0..<side {
                let old = g[y * side + x]
                let new: Float = old < 128 ? 0 : 255
                if new > 0 { out[(y * side + x) >> 3] |= UInt8(0x80 >> (x & 7)) }
                if dither {
                    let e = old - new
                    add(x + 1, y, e * 7 / 16)
                    add(x - 1, y + 1, e * 3 / 16)
                    add(x, y + 1, e * 5 / 16)
                    add(x + 1, y + 1, e * 1 / 16)
                }
            }
        }
        return out
    }

    /// Die 5000 Byte wieder als Bild (für die Vorschau).
    static func preview(from bits: Data) -> UIImage? {
        guard bits.count == byteCount else { return nil }
        var px = [UInt8](repeating: 0, count: side * side)
        for i in 0..<(side * side) where bits[i >> 3] & UInt8(0x80 >> (i & 7)) != 0 { px[i] = 255 }
        var image: UIImage?
        px.withUnsafeMutableBytes { buf in
            if let c = CGContext(data: buf.baseAddress, width: side, height: side, bitsPerComponent: 8, bytesPerRow: side,
                                 space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue),
               let cg = c.makeImage() {
                image = UIImage(cgImage: cg)
            }
        }
        return image
    }
}
