"""Interactive Streamlit Inspection UI for eRST-GraphRAG chronic-care memory (Section 11)."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile

_SRC_ROOT = Path(__file__).resolve().parents[2]
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from carememory.eval.baselines import RuleDecisionReader, run_b3_filtered_recency_rag
from carememory.gateway import MemoryGateway
from carememory.gen.build import generate_patient_bundle
from carememory.ingest.validate import ingest_event
from carememory.models import day_to_iso


def build_demo_gateway(seed: int = 1234, noise_multiplier: int = 10) -> tuple[MemoryGateway, dict, Path]:
    """Initialize a fresh synthetic patient workspace backed by temporary SQLite + keyfile."""
    tmpdir = Path(tempfile.mkdtemp(prefix="carememory_ui_"))
    db_file = tmpdir / "demo.sqlite3"
    pid = "SYN-00001"
    gw = MemoryGateway(db_path=str(db_file), embed_backend="hashed", single_patient_id=pid)
    events, probes = generate_patient_bundle(
        patient_id=pid, seed=seed, noise_multiplier=noise_multiplier
    )
    gw.grant_consent(
        patient_id=pid,
        purposes=["care_planning", "medication_review"],
        sensitivities=["mental_health"],
        granted_tx=day_to_iso(1),
        consent_id=f"{pid}-cns-mh",
    )
    for ev in events:
        ingest_event(gw, ev, mode="oracle")
    return gw, probes, db_file


def render_app() -> None:
    import streamlit as st

    st.set_page_config(page_title="CareMemory eRST-GraphRAG", layout="wide")
    st.title("eRST-GraphRAG Chronic-Care Memory Inspector")
    st.caption("Synthetic research demonstration only — SQLite bitemporal CSU graph + G1 closure.")

    if "gw_bundle" not in st.session_state:
        st.session_state["gw_bundle"] = build_demo_gateway()

    gw, probes, db_file = st.session_state["gw_bundle"]
    pid = probes["patient_id"]
    reader = RuleDecisionReader()

    with st.sidebar:
        st.subheader("Controls")
        role = st.selectbox(
            "Acting Agent Role",
            ["decision_support", "monitoring", "triage", "clinician"],
            index=1,
        )
        purpose_map = {
            "monitoring": "anomaly_check",
            "triage": "intake",
            "decision_support": "medication_review",
            "clinician": "care_planning",
        }
        purpose = purpose_map[role]
        budget = st.slider("Token Budget", min_value=120, max_value=1200, value=400, step=40)
        if st.button("Reset Demo Patient"):
            gw.close()
            st.session_state["gw_bundle"] = build_demo_gateway()
            st.rerun()

    # Side-by-side baseline B3 vs eRST-GraphRAG on Scenario S1
    st.header("1. Side-by-Side: Strong Baseline (B3) vs eRST-GraphRAG on S1")
    p1 = probes["scenarios"]["S1"]
    col_b3, col_erst = st.columns(2)

    b3_res = run_b3_filtered_recency_rag(
        gw.store,
        gw.embedder,
        gw.policy,
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query=p1["query"],
        t=p1["t_breach"],
        x=p1["t_breach"],
        budget=budget,
    )
    erst_res = gw.assemble(
        agent="ui-inspector",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query=p1["query"],
        t=p1["t_breach"],
        x=p1["t_breach"],
        budget=budget,
    )

    with col_b3:
        st.subheader("Baseline B3 (Filtered Vector + Recency)")
        st.metric("Reader Decision", reader.decide_s1(b3_res.text))
        st.metric("Tokens Used", b3_res.tokens)
        st.code(b3_res.text or "[EMPTY]", language="text")

    with col_erst:
        st.subheader("eRST-GraphRAG (G1 Bundle Closure + Witness)")
        st.metric("Reader Decision", reader.decide_s1(erst_res.text))
        st.metric("Tokens Used", erst_res.manifest.used_tokens)
        st.code(erst_res.text, language="text")

    tab_cur, tab_bt, tab_scope, tab_aud, tab_cnf = st.tabs(
        [
            "Current Belief",
            "Bitemporal Timeline",
            "Agent Scope & Stubs",
            "Narrated Audit Trail",
            "Conflicts & Crypto-Shredding (S6)",
        ]
    )

    with tab_cur:
        st.subheader("Current Active Belief CSUs")
        rows = gw.current_belief(
            agent="ui-user", role_name=role, purpose=purpose, patient_id=pid, now_tx=day_to_iso(90)
        )
        st.dataframe(rows, use_container_width=True)

    with tab_bt:
        st.subheader("What Was True vs. What Did We Believe Then?")
        t_day = st.slider("Clinical valid time (t day)", min_value=1, max_value=90, value=15)
        tau_day = st.slider("As-believed transaction time (tau day)", min_value=1, max_value=90, value=15)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**`true_at(Day {t_day})`**")
            st.json(
                [
                    {k: r[k] for k in ("csu_id", "kind", "slot", "body", "valid_from", "valid_to")}
                    for r in gw.true_at(agent="ui-user", role_name=role, purpose=purpose, patient_id=pid, t=day_to_iso(t_day), now_tx=day_to_iso(90))
                    if not r["csu_id"].startswith(f"{pid}-noise")
                ]
            )
        with c2:
            st.markdown(f"**`believed_at(Day {tau_day})`**")
            st.json(
                [
                    {k: r[k] for k in ("csu_id", "kind", "slot", "body", "tx_from", "tx_to")}
                    for r in gw.believed_at(agent="ui-user", role_name=role, purpose=purpose, patient_id=pid, tau=day_to_iso(tau_day))
                    if not r["csu_id"].startswith(f"{pid}-noise")
                ]
            )

    with tab_scope:
        st.subheader("Role Policy & Governance Stub Inspection")
        st.json(gw.policy.roles)
        p6 = probes["scenarios"]["S6"]
        res_stub = gw.assemble(
            agent="ui-scope-test",
            role_name=role,
            purpose=purpose,
            patient_id=pid,
            query=p6["query"],
            t=day_to_iso(65),
            x=day_to_iso(65),
            budget=budget,
        )
        st.markdown("**Governance Stubs Emitted:**")
        st.json([vars(s) for s in res_stub.manifest.stubs])

    with tab_aud:
        st.subheader("Hash-Chained Narrated Audit Trail")
        ok, bad_seq = gw.verify_audit()
        st.success(f"Audit Chain Verified: {ok}") if ok else st.error(f"Tamper detected at seq {bad_seq}")
        narrated = gw.narrate_audit(
            agent="ui-clin", role_name="clinician", purpose="audit", patient_id=pid, limit=30
        )
        for item in narrated:
            st.write(f"- **Seq #{item['seq']}**: {item['sentence']}")

    with tab_cnf:
        st.subheader("Open Conflicts & S6 Crypto-Shredding")
        st.json(gw.list_conflicts(pid, status=None))
        p6 = probes["scenarios"]["S6"]
        if st.button("Execute Crypto-Shredding on S6 Sensitive Note"):
            rep = gw.request_delete(
                agent="ui-clin",
                role_name="clinician",
                purpose="deletion",
                patient_id=pid,
                target_csu_id=p6["sensitive_note_id"],
                reason="UI two-minute script demonstration",
                tx_now=p6["t_delete"],
            )
            st.json(vars(rep))


if __name__ == "__main__":
    render_app()
