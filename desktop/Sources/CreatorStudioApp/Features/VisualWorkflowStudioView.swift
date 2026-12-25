import AppKit
import SwiftUI
import UniformTypeIdentifiers

/// Native SwiftUI Visual Workflow Studio — infinite pannable/zoomable graph canvas (no WebView).
public struct VisualWorkflowStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var selectedGraphID: String?
    @State private var draftGraph: GraphPayloadDTO = GraphPayloadDTO()
    @State private var draftName: String = ""
    @State private var selectedNodeIDs: Set<String> = []
    @State private var clipboardNodes: [GraphNodeDTO] = []
    @State private var undoStack: [GraphPayloadDTO] = []
    @State private var redoStack: [GraphPayloadDTO] = []

    @State private var pan: CGSize = .zero
    @State private var dragStartPan: CGSize = .zero
    @State private var zoom: CGFloat = 1.0
    @State private var snapToGrid: Bool = true
    @State private var marqueeMode: Bool = false
    @State private var marqueeStart: CGPoint?
    @State private var marqueeCurrent: CGPoint?
    @State private var nodeSearch: String = ""
    @State private var pendingConnectFrom: (nodeID: String, port: String)?
    @State private var validationResult: GraphValidationDTO?
    @State private var activeRun: GraphRunDTO?

    private let nodeWidth: CGFloat = 188
    private let gridSize: CGFloat = 20

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var currentGraph: GraphWorkflowDTO? {
        vm.graphWorkflows.first(where: { $0.id == selectedGraphID }) ?? vm.graphWorkflows.first
    }

    private var filteredCatalog: [NodeTypeSpecDTO] {
        if nodeSearch.trimmingCharacters(in: .whitespaces).isEmpty { return vm.graphCatalog }
        return vm.graphCatalog.filter {
            $0.label.localizedCaseInsensitiveContains(nodeSearch)
                || $0.category.localizedCaseInsensitiveContains(nodeSearch)
        }
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Workflow Studio", tr: "İş Akışı Stüdyosu"),
                subtitle: currentGraph.map { "\($0.name) · v\($0.version) (\($0.status))" }
                    ?? AppStrings.t("Native DAG canvas backed by real MLX execution", tr: "Gerçek MLX çalıştırmalı doğal grafik tuvali")
            ) {
                HStack(spacing: Spacing.sm) {
                    Toggle(AppStrings.t("Snap", tr: "Izgara"), isOn: $snapToGrid)
                        .toggleStyle(.checkbox)
                    Button(AppStrings.t("Fit", tr: "Sığdır")) {
                        pan = .zero; zoom = 1.0
                    }.buttonStyle(.bordered)
                    Button(AppStrings.t("Undo", tr: "Geri")) { undo() }
                        .buttonStyle(.bordered).disabled(undoStack.isEmpty)
                    Button(AppStrings.t("Redo", tr: "İleri")) { redo() }
                        .buttonStyle(.bordered).disabled(redoStack.isEmpty)
                    Button(AppStrings.t("Validate", tr: "Doğrula")) {
                        Task {
                            if let g = currentGraph {
                                validationResult = await vm.validateGraphWorkflow(g.id)
                            }
                        }
                    }.buttonStyle(.bordered).disabled(currentGraph == nil)
                    Button(AppStrings.t("Save Draft", tr: "Kaydet")) {
                        Task {
                            if let g = currentGraph, !g.isTemplate, g.status != "published" {
                                await vm.saveGraphWorkflow(id: g.id, name: draftName, graph: draftGraph)
                            }
                        }
                    }
                    .buttonStyle(.bordered)
                    .disabled(currentGraph == nil || currentGraph?.isTemplate == true || currentGraph?.status == "published")
                    Button(AppStrings.t("Run", tr: "Çalıştır")) {
                        Task {
                            if let g = currentGraph {
                                activeRun = await vm.runGraphWorkflow(g.id)
                            }
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(theme.accent)
                    .disabled(!vm.isConnected || currentGraph == nil)
                }
            }

            HSplitView {
                // Left sidebar: Saved Workflows + Searchable 14-node Library
                VStack(spacing: 0) {
                    HStack {
                        Text(AppStrings.t("Templates & Graphs", tr: "Şablonlar ve Akışlar"))
                            .font(AppTypography.metadata.weight(.semibold))
                            .foregroundStyle(theme.textMuted)
                        Spacer()
                        Button(AppStrings.t("Duplicate", tr: "Kopyala")) {
                            if let g = currentGraph {
                                Task {
                                    if let clone = await vm.duplicateGraphWorkflow(g.id) {
                                        selectedGraphID = clone.id
                                    }
                                }
                            }
                        }.buttonStyle(.borderless).disabled(currentGraph == nil)
                    }
                    .padding(Spacing.sm)
                    .background(theme.surface)

                    List(vm.graphWorkflows, selection: $selectedGraphID) { g in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(g.name).font(AppTypography.secondary.weight(.medium)).lineLimit(1)
                                Spacer()
                                if g.isTemplate { StatusBadge("TPL", tone: .accent) }
                            }
                            Text("v\(g.version) · \(g.status) · \(g.graph.nodes.count) nodes")
                                .font(AppTypography.mono)
                                .foregroundStyle(theme.textMuted)
                        }
                        .tag(g.id)
                    }
                    .frame(minHeight: 160, maxHeight: 240)

                    Divider()
                    TextField(AppStrings.t("Search node library…", tr: "Düğüm ara…"), text: $nodeSearch)
                        .textFieldStyle(.roundedBorder)
                        .padding(Spacing.sm)
                    List(filteredCatalog) { spec in
                        HStack {
                            VStack(alignment: .leading, spacing: 1) {
                                Text(spec.label).font(AppTypography.secondary.weight(.medium))
                                Text(spec.category).font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                            }
                            Spacer()
                            Button {
                                addNode(spec)
                            } label: { Image(systemName: "plus.circle") }
                            .buttonStyle(.borderless)
                            .accessibilityLabel("Add \(spec.label) node")
                        }
                    }
                }
                .frame(minWidth: 230, maxWidth: 270)
                .background(theme.sidebar)

                // Center: Native Infinite Pannable/Zoomable Canvas + Minimap
                ZStack(alignment: .bottomTrailing) {
                    GeometryReader { _ in
                        ZStack {
                            theme.canvas
                            gridLayer
                            edgesLayer
                            nodesLayer
                            if let s = marqueeStart, let c = marqueeCurrent {
                                let rect = CGRect(
                                    x: min(s.x, c.x),
                                    y: min(s.y, c.y),
                                    width: abs(c.x - s.x),
                                    height: abs(c.y - s.y)
                                )
                                Rectangle()
                                    .fill(theme.accent.opacity(0.14))
                                    .overlay(Rectangle().stroke(theme.accent, style: StrokeStyle(lineWidth: 1, dash: [5, 3])))
                                    .frame(width: rect.width, height: rect.height)
                                    .position(x: rect.midX, y: rect.midY)
                                    .allowsHitTesting(false)
                            }
                        }
                        .scaleEffect(zoom, anchor: .topLeading)
                        .offset(pan)
                        .clipped()
                        .contentShape(Rectangle())
                        .gesture(
                            DragGesture()
                                .onChanged { val in
                                    if marqueeMode {
                                        let start = CGPoint(
                                            x: (val.startLocation.x - pan.width) / max(zoom, 0.2),
                                            y: (val.startLocation.y - pan.height) / max(zoom, 0.2)
                                        )
                                        let cur = CGPoint(
                                            x: (val.location.x - pan.width) / max(zoom, 0.2),
                                            y: (val.location.y - pan.height) / max(zoom, 0.2)
                                        )
                                        marqueeStart = start
                                        marqueeCurrent = cur
                                    } else {
                                        pan = CGSize(width: dragStartPan.width + val.translation.width, height: dragStartPan.height + val.translation.height)
                                    }
                                }
                                .onEnded { _ in
                                    if marqueeMode, let s = marqueeStart, let c = marqueeCurrent {
                                        let rect = CGRect(
                                            x: min(s.x, c.x),
                                            y: min(s.y, c.y),
                                            width: abs(c.x - s.x),
                                            height: abs(c.y - s.y)
                                        )
                                        selectedNodeIDs = Set(draftGraph.nodes.compactMap { n in
                                            let nRect = CGRect(x: n.position.x, y: n.position.y, width: nodeWidth, height: 76)
                                            return rect.intersects(nRect) ? n.id : nil
                                        })
                                        marqueeStart = nil
                                        marqueeCurrent = nil
                                    } else {
                                        dragStartPan = pan
                                    }
                                }
                        )
                        .onTapGesture {
                            selectedNodeIDs.removeAll()
                            pendingConnectFrom = nil
                        }
                    }
                    .frame(minWidth: 420)

                    // Minimap overlay
                    minimapView
                        .padding(Spacing.md)
                }

                // Right Inspector: Node Params + Validation + Live Run Status + JSON Import/Export
                ScrollView {
                    VStack(alignment: .leading, spacing: Spacing.md) {
                        InspectorSection(AppStrings.t("Workflow Actions", tr: "İş Akışı İşlemleri")) {
                            TextField(AppStrings.t("Name", tr: "Ad"), text: $draftName).textFieldStyle(.roundedBorder)
                            HStack {
                                Button(AppStrings.t("Publish", tr: "Yayınla")) {
                                    if let g = currentGraph {
                                        Task { await vm.publishGraphWorkflow(g.id) }
                                    }
                                }
                                .buttonStyle(.bordered)
                                .disabled(currentGraph == nil || currentGraph?.status == "published")
                                Button(AppStrings.t("Import JSON", tr: "JSON İçe Aktar")) {
                                    importJSON()
                                }
                                .buttonStyle(.bordered)
                                Button(marqueeMode ? AppStrings.t("Select: Marquee", tr: "Seçim: Çerçeve") : AppStrings.t("Select: Pan", tr: "Seçim: Kaydır")) {
                                    marqueeMode.toggle()
                                }
                                .buttonStyle(.bordered)
                                .accessibilityLabel("Toggle marquee selection mode")
                                Button(AppStrings.t("Export JSON", tr: "JSON Dışa Aktar")) {
                                    exportJSON()
                                }
                                .buttonStyle(.bordered)
                            }
                        }

                        if let val = validationResult {
                            InspectorSection(AppStrings.t("Validation", tr: "Doğrulama")) {
                                StatusBadge(val.valid ? "VALID DAG" : "INVALID", tone: val.valid ? .success : .error)
                                ForEach(val.errors, id: \.self) { err in
                                    Text("• \(err)").font(AppTypography.metadata).foregroundStyle(theme.error)
                                }
                            }
                        }

                        if let run = activeRun ?? vm.graphRuns.first(where: { $0.graphID == currentGraph?.id }) {
                            InspectorSection(AppStrings.t("Live Execution", tr: "Canlı Çalışma")) {
                                HStack {
                                    StatusBadge(run.status.uppercased(), tone: run.status == "succeeded" ? .success : (run.status == "running" ? .accent : (run.status == "failed" ? .error : .warning)))
                                    Spacer()
                                    if run.status == "running" {
                                        Button(AppStrings.t("Stop", tr: "Durdur")) {
                                            Task { activeRun = await vm.cancelGraphRun(run.id) }
                                        }
                                        .buttonStyle(.bordered)
                                    }
                                }
                                ForEach(draftGraph.nodes) { n in
                                    if let st = run.nodeStates[n.id] {
                                        HStack {
                                            Text(n.label).font(AppTypography.metadata).lineLimit(1)
                                            Spacer()
                                            Text("\(st.status) · \(st.elapsedMS)ms")
                                                .font(AppTypography.mono)
                                                .foregroundStyle(theme.textMuted)
                                        }
                                    }
                                }
                            }
                        }

                        if let selID = selectedNodeIDs.first, let idx = draftGraph.nodes.firstIndex(where: { $0.id == selID }) {
                            InspectorSection(AppStrings.t("Selected Node", tr: "Seçili Düğüm")) {
                                TextField("Label", text: $draftGraph.nodes[idx].label).textFieldStyle(.roundedBorder)
                                Text("Type: \(draftGraph.nodes[idx].type)").font(AppTypography.mono).foregroundStyle(theme.textMuted)
                                ForEach(Array(draftGraph.nodes[idx].params.keys.sorted()), id: \.self) { key in
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(key).font(AppTypography.metadata).foregroundStyle(theme.textSecondary)
                                        TextField(key, text: Binding(
                                            get: { draftGraph.nodes[idx].params[key] ?? "" },
                                            set: { draftGraph.nodes[idx].params[key] = $0 }
                                        ))
                                        .textFieldStyle(.roundedBorder)
                                    }
                                }
                                HStack {
                                    Button(AppStrings.t("Copy", tr: "Kopyala")) {
                                        clipboardNodes = draftGraph.nodes.filter { selectedNodeIDs.contains($0.id) }
                                    }.buttonStyle(.bordered)
                                    Button(AppStrings.t("Paste", tr: "Yapıştır")) {
                                        pasteNodes()
                                    }.buttonStyle(.bordered).disabled(clipboardNodes.isEmpty)
                                    Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                                        deleteSelectedNodes()
                                    }.buttonStyle(.borderless)
                                }
                            }
                        }
                    }
                    .padding(Spacing.md)
                }
                .frame(minWidth: 250, idealWidth: 290, maxWidth: 340)
                .background(theme.sidebar)
            }
        }
        .background(theme.canvas)
        .task(id: currentGraph?.id) {
            if let g = currentGraph {
                draftGraph = g.graph
                draftName = g.name
                validationResult = nil
                undoStack.removeAll()
                redoStack.removeAll()
            }
        }
    }

    private var gridLayer: some View {
        Canvas { ctx, size in
            let step = gridSize * 2
            var x: CGFloat = -600
            while x < size.width + 1200 {
                var p = Path(); p.move(to: CGPoint(x: x, y: -600)); p.addLine(to: CGPoint(x: x, y: size.height + 1200))
                ctx.stroke(p, with: .color(theme.border.opacity(0.28)), lineWidth: 0.5)
                x += step
            }
            var y: CGFloat = -600
            while y < size.height + 1200 {
                var p = Path(); p.move(to: CGPoint(x: -600, y: y)); p.addLine(to: CGPoint(x: size.width + 1200, y: y))
                ctx.stroke(p, with: .color(theme.border.opacity(0.28)), lineWidth: 0.5)
                y += step
            }
        }
        .allowsHitTesting(false)
    }

    private var edgesLayer: some View {
        Canvas { ctx, _ in
            for e in draftGraph.edges {
                guard let s = draftGraph.nodes.first(where: { $0.id == e.sourceNodeID }),
                      let t = draftGraph.nodes.first(where: { $0.id == e.targetNodeID }) else { continue }
                let start = CGPoint(x: s.position.x + nodeWidth, y: s.position.y + 38)
                let end = CGPoint(x: t.position.x, y: t.position.y + 38)
                var path = Path()
                path.move(to: start)
                path.addCurve(to: end, control1: CGPoint(x: start.x + 55, y: start.y), control2: CGPoint(x: end.x - 55, y: end.y))
                ctx.stroke(path, with: .color(theme.accent.opacity(0.85)), lineWidth: 2)
            }
        }
        .allowsHitTesting(false)
    }

    private var nodesLayer: some View {
        ForEach(Array(draftGraph.nodes.enumerated()), id: \.element.id) { idx, node in
            let isSel = selectedNodeIDs.contains(node.id)
            let runState = (activeRun ?? vm.graphRuns.first(where: { $0.graphID == currentGraph?.id }))?.nodeStates[node.id]
            let borderColor: Color = {
                if isSel { return theme.accent }
                switch runState?.status {
                case "succeeded": return theme.success
                case "running": return theme.accent
                case "failed": return theme.error
                case "skipped": return theme.textMuted
                case "awaiting_human_approval": return theme.warning
                default: return theme.border
                }
            }()

            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(node.label).font(AppTypography.secondary.weight(.semibold)).lineLimit(1)
                    Spacer()
                    if let st = runState {
                        Circle().fill(borderColor).frame(width: 7, height: 7)
                        Text(st.status.prefix(4).uppercased()).font(.system(size: 8, design: .monospaced)).foregroundStyle(theme.textMuted)
                    }
                }
                Text(node.type).font(AppTypography.mono).foregroundStyle(theme.textMuted).lineLimit(1)
                HStack {
                    if let spec = vm.graphCatalog.first(where: { $0.type == node.type }), let firstIn = spec.inputs.first {
                        Button("◦ \(firstIn.name)") {
                            if let from = pendingConnectFrom, from.nodeID != node.id {
                                pushUndo()
                                let edge = GraphEdgeDTO(
                                    id: "e-\(UUID().uuidString.prefix(6))",
                                    sourceNodeID: from.nodeID,
                                    sourcePort: from.port,
                                    targetNodeID: node.id,
                                    targetPort: firstIn.name
                                )
                                draftGraph.edges.append(edge)
                                pendingConnectFrom = nil
                            }
                        }
                        .font(.system(size: 9, design: .monospaced))
                        .buttonStyle(.borderless)
                    }
                    Spacer()
                    if let spec = vm.graphCatalog.first(where: { $0.type == node.type }), let firstOut = spec.outputs.first {
                        Button("\(firstOut.name) ◦") {
                            pendingConnectFrom = (node.id, firstOut.name)
                        }
                        .font(.system(size: 9, design: .monospaced))
                        .foregroundStyle(pendingConnectFrom?.nodeID == node.id ? theme.accent : theme.textSecondary)
                        .buttonStyle(.borderless)
                    }
                }
            }
            .padding(Spacing.sm)
            .frame(width: nodeWidth, alignment: .leading)
            .background(theme.surface)
            .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(borderColor, lineWidth: isSel ? 2 : 1))
            .cornerRadius(Radii.panel)
            .position(x: node.position.x + nodeWidth / 2, y: node.position.y + 38)
            .onTapGesture { selectedNodeIDs = [node.id] }
            .gesture(
                DragGesture()
                    .onChanged { val in
                        var nx = node.position.x + val.translation.width
                        var ny = node.position.y + val.translation.height
                        if snapToGrid {
                            nx = (nx / gridSize).rounded() * gridSize
                            ny = (ny / gridSize).rounded() * gridSize
                        }
                        draftGraph.nodes[idx].position = GraphPositionDTO(x: nx, y: ny)
                    }
            )
            .contextMenu {
                Button(AppStrings.t("Duplicate", tr: "Kopyala")) {
                    pushUndo()
                    var copy = node
                    copy = GraphNodeDTO(id: "n-\(UUID().uuidString.prefix(6))", type: node.type, label: "\(node.label) Copy", position: GraphPositionDTO(x: node.position.x + 30, y: node.position.y + 30), params: node.params)
                    draftGraph.nodes.append(copy)
                }
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    selectedNodeIDs = [node.id]
                    deleteSelectedNodes()
                }
            }
        }
    }

    private var minimapView: some View {
        Canvas { ctx, size in
            let scale: CGFloat = 0.09
            for n in draftGraph.nodes {
                let rect = CGRect(x: 8 + n.position.x * scale, y: 8 + n.position.y * scale, width: 16, height: 8)
                ctx.fill(Path(roundedRect: rect, cornerRadius: 2), with: .color(selectedNodeIDs.contains(n.id) ? theme.accent : theme.textMuted.opacity(0.6)))
            }
        }
        .frame(width: 120, height: 70)
        .background(theme.surface.opacity(0.9))
        .overlay(RoundedRectangle(cornerRadius: Radii.control).stroke(theme.border))
        .cornerRadius(Radii.control)
    }

    private func pushUndo() {
        undoStack.append(draftGraph)
        redoStack.removeAll()
    }

    private func undo() {
        guard let prev = undoStack.popLast() else { return }
        redoStack.append(draftGraph)
        draftGraph = prev
    }

    private func redo() {
        guard let nxt = redoStack.popLast() else { return }
        undoStack.append(draftGraph)
        draftGraph = nxt
    }

    private func addNode(_ spec: NodeTypeSpecDTO) {
        pushUndo()
        let node = GraphNodeDTO(
            id: "n-\(UUID().uuidString.prefix(6))",
            type: spec.type,
            label: spec.label,
            position: GraphPositionDTO(x: 120 + Double(draftGraph.nodes.count * 24), y: 120 + Double(draftGraph.nodes.count * 24))
        )
        draftGraph.nodes.append(node)
        selectedNodeIDs = [node.id]
    }

    private func deleteSelectedNodes() {
        guard !selectedNodeIDs.isEmpty else { return }
        pushUndo()
        draftGraph.nodes.removeAll { selectedNodeIDs.contains($0.id) }
        draftGraph.edges.removeAll { selectedNodeIDs.contains($0.sourceNodeID) || selectedNodeIDs.contains($0.targetNodeID) }
        selectedNodeIDs.removeAll()
    }

    private func exportJSON() {
        guard let data = try? JSONEncoder().encode(draftGraph) else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "\(draftName.isEmpty ? "workflow" : draftName).json"
        panel.allowedContentTypes = [.json]
        if panel.runModal() == .OK, let url = panel.url {
            try? data.write(to: url, options: .atomic)
        }
    }

    private func importJSON() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.json]
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do {
            let data = try Data(contentsOf: url)
            let decoded = try JSONDecoder().decode(GraphPayloadDTO.self, from: data)
            pushUndo()
            draftGraph = decoded
            vm.statusMessage = "Imported workflow JSON (\(decoded.nodes.count) nodes)"
        } catch {
            vm.errorMessage = "Invalid workflow JSON: \(error.localizedDescription)"
        }
    }

    private func pasteNodes() {
        guard !clipboardNodes.isEmpty else { return }
        pushUndo()
        var newSelection: Set<String> = []
        for src in clipboardNodes {
            let clone = GraphNodeDTO(
                id: "n-\(UUID().uuidString.prefix(6))",
                type: src.type,
                label: "\(src.label) Copy",
                position: GraphPositionDTO(x: src.position.x + 36, y: src.position.y + 36),
                params: src.params
            )
            draftGraph.nodes.append(clone)
            newSelection.insert(clone.id)
        }
        selectedNodeIDs = newSelection
    }
}
