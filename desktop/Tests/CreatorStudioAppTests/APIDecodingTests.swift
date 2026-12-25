import XCTest
@testable import CreatorStudioApp

final class APIDecodingTests: XCTestCase {
    func testDecodeModelRecordAndCommercialStatus() throws {
        let json = """
        {
          "id": "z-image-turbo-q4",
          "repo": "mflux-community/z-image-turbo-mflux-q4",
          "revision": "f427e257d8e6ffa03edd4d9ac554a05809da456c",
          "runtime": "mflux",
          "architecture": "s3-dit-z-image-turbo",
          "capabilities": ["text-to-image"],
          "quantization": "q4",
          "disk_bytes": 5905580032,
          "measured_peak_memory_mb": 2869.8,
          "license": "Apache-2.0",
          "commercial_status": "allowed",
          "validation_status": "validated"
        }
        """.data(using: .utf8)!

        let model = try JSONDecoder().decode(ModelRecord.self, from: json)
        XCTAssertEqual(model.id, "z-image-turbo-q4")
        XCTAssertTrue(model.isCommercialExportAllowed)
        XCTAssertEqual(model.diskSizeGB, 5.5, accuracy: 0.05)
    }

    func testLoopbackURLGuardRejectsRemoteHost() async {
        do {
            _ = try APIClient(baseURLString: "https://example.com", token: "x")
            XCTFail("Expected invalidLoopbackURL")
        } catch let error as APIError {
            if case .invalidLoopbackURL = error {
                return
            }
            XCTFail("Unexpected APIError: \(error)")
        } catch {
            XCTFail("Unexpected error: \(error)")
        }
    }
}
