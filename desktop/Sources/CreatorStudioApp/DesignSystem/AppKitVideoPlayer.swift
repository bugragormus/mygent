import AVFoundation
import AVKit
import SwiftUI

/// Lightweight AppKit `AVPlayerView` wrapper that avoids SwiftUI's `AVKit.VideoPlayer`
/// (`_AVKit_SwiftUI` bridge) for reliable native macOS video playback.
public struct AppKitVideoPlayer: NSViewRepresentable {
    public let player: AVPlayer

    public init(player: AVPlayer) {
        self.player = player
    }

    public func makeNSView(context: Context) -> AVPlayerView {
        let view = AVPlayerView()
        view.controlsStyle = .inline
        view.showsFullScreenToggleButton = false
        view.videoGravity = .resizeAspect
        view.player = player
        return view
    }

    public func updateNSView(_ nsView: AVPlayerView, context: Context) {
        if nsView.player !== player {
            nsView.player = player
        }
    }
}
