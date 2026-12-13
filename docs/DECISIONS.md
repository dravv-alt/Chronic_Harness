# Preview decisions, B00

1. CareMemory owns the one installation's records and revisions. Bind MemoryGateway(single_patient_id=...) explicitly. Use observe and ingest_event in ingest/validate.py for reviewed inputs, policy.py and config/roles.yaml for worker access. Keep Care Ledger separate. Its harness/worker.py drain and memory.claim/finish inform B08 fencing. No migration or second authority.
2. Desktop synthetic fixtures only. No pairing or network. CareMemory Streamlit build_demo_gateway is a separate demo. Reuse render patterns after scope review. Ledger frontend builds via npm run build in careledger/frontend. Use chronic_preview to avoid shadowing Ledger harness.
3. Direct typed calls then scoped stdio MCP. HTTP disabled pending authenticated tests. No writes from prompts.
4. Hashed local embedding for fixtures. No generator. reader.answer_from_packet is diagnostic only. No automatic model download.
5. B02 uses assemble(requested_slots), answer_visit_field and true_at/believed_at. Preserve exact quotes and cutoffs. UNVERIFIED can cover policy or budget failures. Withhold ambiguous values. No inference of absence. B03 fixed visit brief only.
6. R0 requires offline lifecycle, safety, licensing and clean install evidence including reconstruction of pre-existing dirty dependencies. No release yet. Experiment register already exists and stays intact. New task evidence goes under preview/.
