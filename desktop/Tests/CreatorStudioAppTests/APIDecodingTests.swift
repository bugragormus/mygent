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

    func testDecodeSystemInfoAndWorkflowEnvelope() throws {
        let sysJSON = """
        {
          "version": "0.1.0",
          "worker_mode": "mflux",
          "agent_mode": "mlx",
          "runtime_available": true,
          "capabilities": ["text-to-image", "image-edit"],
          "free_disk_gb": 81.2,
          "min_free_disk_gb": 5.0,
          "memory_free_pct": 52
        }
        """.data(using: .utf8)!
        let sys = try JSONDecoder().decode(SystemInfo.self, from: sysJSON)
        XCTAssertEqual(sys.agentMode, "mlx")
        XCTAssertEqual(sys.memoryFreePct, 52)

        let wfJSON = """
        {
          "started": true,
          "workflow_run": {
            "id": "wf-1",
            "brief": "Coffee mug",
            "status": "running",
            "retry_count": 0,
            "max_retries": 2,
            "created_at": "2026-12-25T00:00:00Z"
          }
        }
        """.data(using: .utf8)!
        let env = try JSONDecoder().decode(WorkflowRunEnvelope.self, from: wfJSON)
        XCTAssertTrue(env.started)
        XCTAssertEqual(env.workflowRun.status, "running")
    }

    func testDecodePhase4DTOsAndThemeTokens() throws {
        let defJSON = """
        {
          "id": "campaign-standard-v1",
          "name": "Standard Campaign",
          "version": 1,
          "description": "Multi-agent",
          "entry_step_id": "plan",
          "steps": [
            {
              "id": "plan",
              "agent_id": "campaign-planner",
              "capability": "planning",
              "on_success": "human_review",
              "on_retry": null,
              "on_failure": "failed",
              "max_retries": 1
            }
          ]
        }
        """.data(using: .utf8)!
        let def = try JSONDecoder().decode(WorkflowDefinitionRecord.self, from: defJSON)
        XCTAssertEqual(def.steps.count, 1)
        XCTAssertEqual(def.entryStepID, "plan")

        let assignJSON = """
        {"characters": ["c1"], "agents": ["campaign-planner"]}
        """.data(using: .utf8)!
        let assign = try JSONDecoder().decode(ProjectAssignmentsRecord.self, from: assignJSON)
        XCTAssertEqual(assign.agents, ["campaign-planner"])
        XCTAssertEqual(AppAppearance.allCases.count, 3)
    }

    func testDecodePhase5GraphWorkflowAndNodeParams() throws {
        let json = """
        {
          "id": "tpl-text-to-image",
          "project_id": null,
          "name": "Text-to-Image",
          "description": "Direct",
          "version": 1,
          "status": "published",
          "is_template": true,
          "graph": {
            "nodes": [
              {"id": "n1", "type": "image_generation", "label": "Gen", "position": {"x": 100, "y": 120}, "params": {"steps": 9, "model_id": "z-image-turbo-q4"}}
            ],
            "edges": []
          }
        }
        """.data(using: .utf8)!
        let wf = try JSONDecoder().decode(GraphWorkflowDTO.self, from: json)
        XCTAssertEqual(wf.id, "tpl-text-to-image")
        XCTAssertEqual(wf.graph.nodes[0].params["steps"], "9")
        XCTAssertEqual(wf.graph.nodes[0].params["model_id"], "z-image-turbo-q4")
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
