PRAGMA foreign_keys=ON;
PRAGMA secure_delete=ON;

CREATE TABLE IF NOT EXISTS csu (
  csu_id TEXT PRIMARY KEY,
  patient_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  slot TEXT,
  nuclearity TEXT NOT NULL CHECK(nuclearity IN ('N', 'S')),
  sensitivity TEXT NOT NULL DEFAULT 'general',
  authority INTEGER NOT NULL DEFAULT 2,
  payload_enc BLOB,
  key_id TEXT,
  text_hmac TEXT,
  author_agent TEXT NOT NULL,
  basis_ids TEXT,
  derived_from TEXT,
  valid_from TEXT NOT NULL,
  valid_to TEXT,
  initial_valid_to TEXT,
  tx_from TEXT NOT NULL,
  tx_to TEXT,
  lineage_id TEXT,
  operation_id TEXT,
  operation_hash TEXT,
  state TEXT NOT NULL DEFAULT 'active'
    CHECK(state IN ('active', 'needs_review', 'tombstoned'))
);

CREATE TABLE IF NOT EXISTS csu_slice (
  slice_id TEXT PRIMARY KEY,
  csu_id TEXT NOT NULL REFERENCES csu(csu_id),
  patient_id TEXT NOT NULL,
  lineage_id TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to TEXT,
  tx_from TEXT NOT NULL,
  tx_to TEXT
);

CREATE TABLE IF NOT EXISTS edge (
  src TEXT NOT NULL REFERENCES csu(csu_id),
  dst TEXT NOT NULL REFERENCES csu(csu_id),
  rel TEXT NOT NULL,
  hard INTEGER NOT NULL,
  tx_from TEXT NOT NULL,
  tx_to TEXT,
  PRIMARY KEY (src, dst, rel, tx_from)
);

CREATE TABLE IF NOT EXISTS conflict (
  conflict_id TEXT PRIMARY KEY,
  patient_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  csu_a TEXT,
  csu_b TEXT,
  status TEXT NOT NULL DEFAULT 'open',
  opened_tx TEXT NOT NULL,
  resolved_tx TEXT,
  resolution_csu_id TEXT
);

CREATE TABLE IF NOT EXISTS consent (
  consent_id TEXT PRIMARY KEY,
  patient_id TEXT NOT NULL,
  purposes TEXT NOT NULL,
  sensitivities TEXT NOT NULL,
  role_names TEXT,
  granted_tx TEXT NOT NULL,
  expires_tx TEXT,
  revoked_tx TEXT
);

CREATE TABLE IF NOT EXISTS audit (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  body TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  entry_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS derived_index (
  artifact_id TEXT PRIMARY KEY,
  artifact_type TEXT NOT NULL CHECK(artifact_type IN ('embedding', 'summary')),
  patient_id TEXT NOT NULL,
  derived_from TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  text TEXT,
  vector BLOB,
  created_tx TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_queue (
  queue_id TEXT PRIMARY KEY,
  patient_id TEXT NOT NULL,
  author_agent TEXT NOT NULL,
  raw_text TEXT NOT NULL,
  proposed_json TEXT NOT NULL,
  reason TEXT NOT NULL,
  confidence REAL NOT NULL,
  created_tx TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS csu_patient ON csu(patient_id, kind, slot);
CREATE INDEX IF NOT EXISTS csu_temporal ON csu(patient_id, valid_from, valid_to, tx_from, tx_to);
CREATE INDEX IF NOT EXISTS csu_slice_lookup ON csu_slice(patient_id, tx_from, tx_to, valid_from, valid_to, csu_id);
CREATE INDEX IF NOT EXISTS csu_slice_csu ON csu_slice(csu_id, tx_to);
CREATE INDEX IF NOT EXISTS edge_src ON edge(src);
CREATE INDEX IF NOT EXISTS edge_dst ON edge(dst);
CREATE INDEX IF NOT EXISTS derived_patient ON derived_index(patient_id, artifact_type);

CREATE VIRTUAL TABLE IF NOT EXISTS csu_fts USING fts5(csu_id UNINDEXED, body);
