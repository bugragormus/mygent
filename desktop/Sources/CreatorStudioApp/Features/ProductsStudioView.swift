import AppKit
import SwiftUI
import UniformTypeIdentifiers

/// Phase 9 — Product Studio: import real product photos or generate fictional products,
/// lock approved references, and propagate them into campaign generation & QA.
public struct ProductsStudioView: View {
    @Environment(\.theme) private var theme
    @ObservedObject var vm: StudioViewModel

    @State private var products: [ProductRecord] = []
    @State private var selectedID: String?
    @State private var newName: String = ""
    @State private var newCategory: String = ""
    @State private var newDesc: String = ""
    @State private var newSynthetic: Bool = false
    @State private var genPrompt: String = ""
    @State private var statusMsg: String?
    @State private var errMsg: String?
    @State private var isWorking: Bool = false
    @State private var isDropTargeted: Bool = false
    @State private var pendingDelete: ProductRecord?

    public init(vm: StudioViewModel) {
        self.vm = vm
    }

    private var selected: ProductRecord? {
        products.first(where: { $0.id == selectedID }) ?? products.first
    }

    public var body: some View {
        VStack(spacing: 0) {
            WorkspaceHeader(
                AppStrings.t("Products", tr: "Ürünler"),
                subtitle: AppStrings.t(
                    "Import real product photos or generate fictional products and lock references for campaigns",
                    tr: "Gerçek ürün fotoğrafları içe aktarın veya kurgusal ürün üretip kampanyalar için kilitleyin"
                )
            ) {
                if isWorking { ProgressView().controlSize(.small) }
            }
            if let errMsg { ErrorBanner(message: errMsg) { self.errMsg = nil } }
            if let statusMsg {
                HStack {
                    Image(systemName: "checkmark.circle").foregroundStyle(theme.success)
                    Text(statusMsg).font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                    Spacer()
                }
                .padding(.horizontal, Spacing.lg).padding(.vertical, Spacing.xs).background(theme.elevated)
            }

            HSplitView {
                VStack(spacing: 0) {
                    List(products, selection: $selectedID) { p in
                        VStack(alignment: .leading, spacing: 2) {
                            HStack {
                                Text(p.name).font(AppTypography.body.weight(.medium))
                                Spacer()
                                if p.isLocked {
                                    Image(systemName: "lock.fill").foregroundStyle(theme.accent).font(.caption)
                                }
                            }
                            Text("\(p.referenceAssetIDs.count) ref · \(p.commercialStatus)")
                                .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                        }
                        .tag(p.id)
                    }
                    Divider()
                    VStack(spacing: Spacing.xs) {
                        TextField(AppStrings.t("Product name", tr: "Ürün adı"), text: $newName).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Category", tr: "Kategori"), text: $newCategory).textFieldStyle(.roundedBorder)
                        TextField(AppStrings.t("Description", tr: "Açıklama"), text: $newDesc).textFieldStyle(.roundedBorder)
                        Toggle(AppStrings.t("Synthetic product", tr: "Kurgusal / sentetik ürün"), isOn: $newSynthetic)
                            .font(AppTypography.metadata)
                        Button(AppStrings.t("Create Product", tr: "Ürün Oluştur")) {
                            Task { await createProduct() }
                        }
                        .buttonStyle(.borderedProminent).tint(theme.accent)
                        .disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty || isWorking)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                    }
                    .padding(Spacing.sm).background(theme.surface)
                }
                .frame(minWidth: 250, maxWidth: 310)

                ScrollView {
                    if let p = selected {
                        VStack(alignment: .leading, spacing: Spacing.lg) {
                            HStack {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(p.name).font(AppTypography.sectionTitle)
                                    Text(p.description.isEmpty ? AppStrings.t("No description", tr: "Açıklama yok") : p.description)
                                        .font(AppTypography.secondary).foregroundStyle(theme.textSecondary)
                                }
                                Spacer()
                                StatusBadge(
                                    p.isLocked ? AppStrings.t("LOCKED", tr: "KİLİTLİ") : AppStrings.t("UNLOCKED", tr: "AÇIK"),
                                    tone: p.isLocked ? .accent : .neutral
                                )
                                StatusBadge(p.commercialStatus.uppercased(), tone: p.commercialStatus == "allowed" ? .success : .warning)
                                Button(AppStrings.t("Duplicate", tr: "Çoğalt")) { Task { await duplicateProduct(p.id) } }
                                    .buttonStyle(.bordered)
                                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) { pendingDelete = p }
                                    .buttonStyle(.bordered)
                            }

                            InspectorSection(AppStrings.t("Product References", tr: "Ürün Referansları")) {
                                let cols = [GridItem(.adaptive(minimum: 130, maximum: 180), spacing: Spacing.md)]
                                LazyVGrid(columns: cols, spacing: Spacing.md) {
                                    ForEach(p.referenceAssetIDs, id: \.self) { aid in
                                        VStack(spacing: 6) {
                                            ZStack(alignment: .topTrailing) {
                                                if let img = vm.thumbnails[aid] {
                                                    Image(nsImage: img).resizable().scaledToFill()
                                                } else {
                                                    theme.canvas.task(id: aid) { await vm.loadThumbnail(for: aid) }
                                                }
                                                if p.lockedReferenceIDs.contains(aid) {
                                                    Image(systemName: "lock.fill")
                                                        .padding(5).background(theme.accent.opacity(0.9))
                                                        .foregroundStyle(.white).clipShape(Circle()).padding(4)
                                                }
                                            }
                                            .frame(height: 112).clipped().cornerRadius(Radii.control)
                                            Button(AppStrings.t("Remove", tr: "Kaldır"), role: .destructive) {
                                                Task { await removeReference(productID: p.id, assetID: aid) }
                                            }
                                            .buttonStyle(.borderless).font(AppTypography.metadata)
                                        }
                                        .padding(6).background(theme.elevated)
                                        .overlay(RoundedRectangle(cornerRadius: Radii.panel).stroke(theme.border, lineWidth: 1))
                                        .cornerRadius(Radii.panel)
                                    }

                                    Button {
                                        if let urls = pickImages() {
                                            Task { await importAndAttach(productID: p.id, urls: urls) }
                                        }
                                    } label: {
                                        VStack(spacing: 8) {
                                            Image(systemName: "plus").font(.system(size: 18, weight: .semibold)).foregroundStyle(theme.accent)
                                            Text(AppStrings.t("Add Photo", tr: "Fotoğraf Ekle")).font(AppTypography.secondary)
                                        }
                                        .frame(maxWidth: .infinity).frame(height: 140)
                                        .background(theme.elevated.opacity(0.6))
                                        .overlay(RoundedRectangle(cornerRadius: Radii.panel).strokeBorder(theme.accent.opacity(0.75), style: StrokeStyle(lineWidth: 1.25, dash: [5, 4])))
                                        .cornerRadius(Radii.panel)
                                    }
                                    .buttonStyle(.plain)
                                }

                                HStack {
                                    Button(p.isLocked ? AppStrings.t("Unlock References", tr: "Kilidi Aç") : AppStrings.t("Lock Approved References", tr: "Onaylı Referansları Kilitle")) {
                                        Task { await toggleLock(p) }
                                    }
                                    .buttonStyle(.borderedProminent).tint(theme.accent)
                                    .disabled(!p.isLocked && p.referenceAssetIDs.isEmpty)
                                    Spacer()
                                }
                            }

                            InspectorSection(AppStrings.t("Generate Fictional Product", tr: "Kurgusal Ürün Üret")) {
                                TextField(AppStrings.t("Describe the product (e.g. matte olive ceramic desk lamp)…", tr: "Ürünü tarif edin (ör. mat zeytin seramik masa lambası)…"), text: $genPrompt)
                                    .textFieldStyle(.roundedBorder)
                                Button(AppStrings.t("Generate 2 Candidates", tr: "2 Aday Üret")) {
                                    Task { await generateCandidates(productID: p.id) }
                                }
                                .buttonStyle(.bordered)
                                .disabled(genPrompt.trimmingCharacters(in: .whitespaces).isEmpty || isWorking)

                                let unattached = vm.assets.filter { a in
                                    let low = a.relativePath.lowercased()
                                    let isImage = !low.hasSuffix(".wav") && !low.hasSuffix(".mp3") && !low.hasSuffix(".mp4")
                                    let sameNonNilProject = (p.projectID != nil && a.projectID == p.projectID)
                                    let promptMatchesName = !p.name.trimmingCharacters(in: .whitespaces).isEmpty
                                        && a.prompt.localizedCaseInsensitiveContains(p.name)
                                    return isImage
                                        && !p.referenceAssetIDs.contains(a.id)
                                        && (sameNonNilProject || promptMatchesName)
                                }
                                if !unattached.isEmpty {
                                    Text(AppStrings.t("Candidates", tr: "Aday Görseller"))
                                        .font(AppTypography.metadata).foregroundStyle(theme.textMuted)
                                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 110, maximum: 150), spacing: Spacing.sm)], spacing: Spacing.sm) {
                                        ForEach(unattached.prefix(8)) { a in
                                            VStack(spacing: 4) {
                                                Group {
                                                    if let img = vm.thumbnails[a.id] {
                                                        Image(nsImage: img).resizable().scaledToFill()
                                                    } else {
                                                        theme.canvas.task(id: a.id) { await vm.loadThumbnail(for: a.id) }
                                                    }
                                                }
                                                .frame(height: 92).clipped().cornerRadius(Radii.control)
                                                Button(AppStrings.t("Attach", tr: "Ekle")) {
                                                    Task { await attachExistingAsset(productID: p.id, assetID: a.id) }
                                                }
                                                .buttonStyle(.bordered).controlSize(.small)
                                            }
                                            .padding(4).background(theme.elevated).cornerRadius(Radii.panel)
                                        }
                                    }
                                }
                            }
                        }
                        .padding(Spacing.xl)
                    } else {
                        EmptyStateCard(
                            icon: "cube.box",
                            title: AppStrings.t("No Product Selected", tr: "Ürün Seçilmedi"),
                            message: AppStrings.t("Create a product to import real photos or generate fictional hero images.", tr: "Gerçek fotoğraf içe aktarmak veya kurgusal ürün üretmek için bir ürün oluşturun.")
                        )
                    }
                }
            }
        }
        .background(theme.canvas)
        .task { await reload() }
        .confirmationDialog(
            AppStrings.t("Delete product?", tr: "Ürün silinsin mi?"),
            isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } })
        ) {
            if let p = pendingDelete {
                Button(AppStrings.t("Delete", tr: "Sil"), role: .destructive) {
                    Task { await deleteProduct(p.id) }
                    pendingDelete = nil
                }
            }
            Button(AppStrings.t("Cancel", tr: "İptal"), role: .cancel) { pendingDelete = nil }
        }
    }

    private func pickImages() -> [URL]? {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        panel.allowedContentTypes = [.png, .jpeg, .webP]
        return panel.runModal() == .OK ? panel.urls : nil
    }

    private func request(_ method: String, path: String, body: [String: Any]? = nil) async throws -> Data {
        guard let base = URL(string: vm.serverURL) else { throw URLError(.badURL) }
        var req = URLRequest(url: base.appendingPathComponent(path))
        req.httpMethod = method
        req.setValue("Bearer \(vm.sessionToken)", forHTTPHeaderField: "Authorization")
        if let body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, resp) = try await URLSession.shared.data(for: req)
        if let http = resp as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            let text = String(data: data, encoding: .utf8) ?? "HTTP \(http.statusCode)"
            throw NSError(domain: "ProductStudio", code: http.statusCode, userInfo: [NSLocalizedDescriptionKey: friendlyAPIError(text)])
        }
        return data
    }

    private func reload() async {
        guard vm.isConnected else { return }
        do {
            let data = try await request("GET", path: "products")
            products = try JSONDecoder().decode([ProductRecord].self, from: data)
            if selectedID == nil { selectedID = products.first?.id }
        } catch { errMsg = error.localizedDescription }
    }

    private func createProduct() async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            var body: [String: Any] = ["name": newName, "category": newCategory, "description": newDesc, "is_synthetic": newSynthetic]
            if let pid = vm.selectedProjectID { body["project_id"] = pid }
            let data = try await request("POST", path: "products", body: body)
            let created = try JSONDecoder().decode(ProductRecord.self, from: data)
            products.insert(created, at: 0)
            selectedID = created.id
            newName = ""; newCategory = ""; newDesc = ""
            statusMsg = AppStrings.t("Created product \(created.name).", tr: "\(created.name) oluşturuldu.")
        } catch { errMsg = error.localizedDescription }
    }

    private func duplicateProduct(_ id: String) async {
        do {
            let data = try await request("POST", path: "products/\(id)/duplicate")
            let dup = try JSONDecoder().decode(ProductRecord.self, from: data)
            products.insert(dup, at: 0)
            selectedID = dup.id
        } catch { errMsg = error.localizedDescription }
    }

    private func deleteProduct(_ id: String) async {
        do {
            _ = try await request("DELETE", path: "products/\(id)")
            products.removeAll { $0.id == id }
            if selectedID == id { selectedID = products.first?.id }
        } catch { errMsg = error.localizedDescription }
    }

    private func importAndAttach(productID: String, urls: [URL]) async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            let client = try APIClient(baseURLString: vm.serverURL, token: vm.sessionToken)
            for u in urls {
                let imp = try await client.importLocalAsset(filePath: u.path, projectID: vm.selectedProjectID)
                vm.assets.insert(imp.asset, at: 0)
                let data = try await request("POST", path: "products/\(productID)/references", body: ["asset_id": imp.asset.id])
                let updated = try JSONDecoder().decode(ProductRecord.self, from: data)
                if let i = products.firstIndex(where: { $0.id == productID }) { products[i] = updated }
            }
            statusMsg = AppStrings.t("Added product photo(s).", tr: "Ürün fotoğrafları eklendi.")
        } catch { errMsg = error.localizedDescription }
    }

    private func attachExistingAsset(productID: String, assetID: String) async {
        do {
            let data = try await request("POST", path: "products/\(productID)/references", body: ["asset_id": assetID])
            let updated = try JSONDecoder().decode(ProductRecord.self, from: data)
            if let i = products.firstIndex(where: { $0.id == productID }) { products[i] = updated }
            statusMsg = AppStrings.t("Attached candidate as product reference.", tr: "Aday görsel ürün referansı olarak eklendi.")
        } catch { errMsg = error.localizedDescription }
    }

    private func removeReference(productID: String, assetID: String) async {
        do {
            let data = try await request("DELETE", path: "products/\(productID)/references/\(assetID)")
            let updated = try JSONDecoder().decode(ProductRecord.self, from: data)
            if let i = products.firstIndex(where: { $0.id == productID }) { products[i] = updated }
        } catch { errMsg = error.localizedDescription }
    }

    private func toggleLock(_ p: ProductRecord) async {
        do {
            let data = try await request("PUT", path: "products/\(p.id)/lock", body: ["locked": !p.isLocked])
            let updated = try JSONDecoder().decode(ProductRecord.self, from: data)
            if let i = products.firstIndex(where: { $0.id == p.id }) { products[i] = updated }
            statusMsg = updated.isLocked
                ? AppStrings.t("Product references locked for campaigns.", tr: "Ürün referansları kampanyalar için kilitlendi.")
                : AppStrings.t("Product references unlocked.", tr: "Ürün referans kilidi açıldı.")
        } catch { errMsg = error.localizedDescription }
    }

    private func generateCandidates(productID: String) async {
        isWorking = true; errMsg = nil
        defer { isWorking = false }
        do {
            _ = try await request("POST", path: "products/\(productID)/generate-candidates", body: ["prompt": genPrompt, "count": 2])
            statusMsg = AppStrings.t("Queued 2 product candidates in Image Studio queue.", tr: "2 ürün adayı Görsel Kuyruğuna eklendi.")
            genPrompt = ""
        } catch { errMsg = error.localizedDescription }
    }
}
