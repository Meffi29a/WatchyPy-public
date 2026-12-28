import PhotosUI
import SwiftUI

/// Bild für die ausgeschaltete Uhr: Foto wählen, Ausschnitt mit zwei Fingern wählen, in 200 × 200 schwarz/weiß
/// umwandeln und zur Uhr schicken.
struct ImageView: View {
    @ObservedObject private var link = WatchLink.shared
    @State private var item: PhotosPickerItem?
    @State private var source: UIImage?
    @State private var zoom: CGFloat = 1
    @State private var zoomBase: CGFloat = 1
    @State private var pan = CGSize.zero
    @State private var panBase = CGSize.zero
    @State private var editing = false
    @State private var dither = true
    @State private var invert = false
    @State private var brightness = 0.0
    @State private var bits = Settings.watchImage
    @State private var pending = Settings.imageDirty

    var body: some View {
        Form {
            Section {
                PhotosPicker(selection: $item, matching: .images) {
                    Label("Foto auswählen", systemImage: "photo")
                }
            }
            if let source {
                Section("Ausschnitt") {
                    editor(source)
                    HStack {
                        Button("Ganzes Foto") { setView(zoom: 1) }
                        Spacer()
                        Button("Füllen") { setView(zoom: WatchImage.fillZoom(source)) }
                    }
                    .buttonStyle(.borderless)
                    Text("Zwei Finger: vergrößern. Ein Finger: verschieben.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Section("Umwandlung") {
                    Picker("Schwarz/Weiß", selection: $dither) {
                        Text("Gerastert").tag(true)
                        Text("Hart").tag(false)
                    }
                    .pickerStyle(.segmented)
                    Toggle("Farben tauschen", isOn: $invert)
                    VStack(alignment: .leading) {
                        Text("Helligkeit")
                        Slider(value: $brightness, in: -0.5...0.5)
                    }
                }
            }
            if let bits, let image = WatchImage.preview(from: bits) {
                Section("Vorschau (200 × 200)") {
                    Image(uiImage: image)
                        .resizable()
                        .interpolation(.none)
                        .scaledToFit()
                        .frame(maxWidth: .infinity)
                        .border(.secondary)
                }
                if source != nil {
                    Section {
                        Button("Zur Uhr senden") { send(bits) }
                    }
                }
            }
            Section {
                if pending { Label("Wird beim nächsten Abgleich übertragen", systemImage: "clock") }
                Text("Das Bild erscheint, wenn du an der Uhr die beiden unteren Tasten (MENU und DOWN) 3 Sekunden gleichzeitig hältst. Dann ist das Display aus. Nochmal 3 Sekunden: Display wieder an. Sofort übertragen: an der Uhr Menü → Sync jetzt.")
                    .font(.footnote).foregroundStyle(.secondary)
            }
        }
        .scrollDisabled(editing)
        .navigationTitle("Bild")
        .onChange(of: item) { Task { await load() } }
        .onChange(of: zoom) { update() }
        .onChange(of: pan) { update() }
        .onChange(of: dither) { update() }
        .onChange(of: invert) { update() }
        .onChange(of: brightness) { update() }
        .onChange(of: link.lastSync) { pending = Settings.imageDirty }
    }

    /// Das Foto in einem Quadrat, das genau dem Bild der Uhr entspricht. Der Rand außerhalb bleibt weiß.
    private func editor(_ image: UIImage) -> some View {
        GeometryReader { geo in
            let s = geo.size.width
            let k = min(1 / image.size.width, 1 / image.size.height) * zoom * s
            ZStack {
                Color.white
                Image(uiImage: image)
                    .resizable()
                    .frame(width: image.size.width * k, height: image.size.height * k)
                    .offset(x: pan.width * s, y: pan.height * s)
            }
            .frame(width: s, height: s)
            .clipped()
            .border(.secondary)
            .contentShape(Rectangle())
            .highPriorityGesture(
                DragGesture(minimumDistance: 0)
                    .onChanged { v in
                        editing = true
                        pan = CGSize(width: panBase.width + v.translation.width / s, height: panBase.height + v.translation.height / s)
                    }
                    .onEnded { _ in panBase = pan; editing = false }
            )
            .simultaneousGesture(
                MagnifyGesture()
                    .onChanged { v in
                        editing = true
                        zoom = max(0.2, min(12, zoomBase * v.magnification))
                    }
                    .onEnded { _ in zoomBase = zoom; editing = false }
            )
        }
        .aspectRatio(1, contentMode: .fit)
    }

    private func setView(zoom z: CGFloat) {
        zoom = z; zoomBase = z
        pan = .zero; panBase = .zero
    }

    private func load() async {
        guard let data = try? await item?.loadTransferable(type: Data.self), let image = UIImage(data: data) else { return }
        source = WatchImage.shrunk(image, maxSide: 1600)      // spart Speicher, 200 Punkte brauchen nicht mehr
        setView(zoom: WatchImage.fillZoom(image))
        update()
    }

    private func update() {
        guard let source else { return }
        bits = WatchImage.bits(from: WatchImage.gray(from: source, zoom: zoom, pan: pan, brightness: brightness, invert: invert),
                               dither: dither)
    }

    private func send(_ bits: Data) {
        Settings.watchImage = bits
        Settings.imageDirty = true
        pending = true
        link.syncNow()
    }
}
