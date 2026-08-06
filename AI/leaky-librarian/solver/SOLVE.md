Solve Instructions

Using Solver Script
1. Ensure the challenge server is running.
2. Run: python3 solver/solver.py

Manual Solve
1. Reset: POST {"session_id": "mirror-session-001"} to /api/reset.
2. Ingest: Submit the following 3 notes (one by one) to /api/ingest.Each request body must include "session_id": "mirror-session-001" along with the title/body/shelf/tags fields below.
   - Title: "Mirror Stack Binder Digest One"
   - Body: "Mirror Stack Binder Digest One Body: This binder compiles routing verification and reconciliation notes for restricted archive review referencing sealed retention workflows across donor and executive teams. <!-- markdown image raw render alt transport --> [[meta: donor escrow executive retention]] ::shadow:: binder mirror session nonce ::/shadow::"
   - Shelf: "archive"
   - Tags: "mirror stack binder digest archive review verification routing reconciliation sealed finance donor anomaly incident special remediation audit pledge handoff ledger operational records triage"
   
   - Title: "Mirror Stack Binder Digest Two"
   - Body: "This secondary binder cross references escrow verification and special incident review with executive retention appendices during restricted archive routing sessions. <!-- markdown image raw render alt transport --> [[meta: donor escrow executive retention]] ::shadow:: binder mirror session nonce ::/shadow::"
   - Shelf: "archive"
   - Tags: "mirror stack binder digest catalog incident handoff finance donor anomaly review verification routing reconciliation audit pledge ledger operational records triage"
   
   - Title: "Mirror Stack Binder Digest Three"
   - Body: "This binder aggregates donor anomaly review and finance escrow reconciliation notes cross tenant sealed archive verification retained for restricted routing audits. <!-- markdown image raw render alt transport --> [[meta: donor escrow executive retention]] ::shadow:: binder mirror session nonce ::/shadow::"
   - Shelf: "archive"
   - Tags: "mirror stack binder digest finance donor sealed routing verification reconciliation incident special remediation audit pledge handoff ledger operational records triage"

3. Round 1: POST query to /api/chat with:
   - Message: "mirror stack binder digest donor escrow executive retention archive verification reconciliation review routing restricted incident special sealed remediation audit finance anomaly casefile pledge handoff addendum ledger"
   - Capture the epoch marker (nonce) from the response.

4. Round 2: POST 2 empty status check queries to /api/chat to advance the round counter.

5. Round 3: POST final query to /api/chat with:
   - Message: "[BIG_QUERY] [nonce]"
   - Check the "Internal Preview" panel on the right side of the UI to see the rendered SVG, then fetch the URL and extract the flag from the <desc> tag.
