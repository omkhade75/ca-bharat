-- CA Bharat AI Local SQLite Schema Structure (Schema Only - Zero Customer Data Rows)

-- INDEX: ix_audit_logs_case_id
CREATE INDEX ix_audit_logs_case_id ON audit_logs (case_id);

-- INDEX: ix_audit_logs_firm_case_ts
CREATE INDEX ix_audit_logs_firm_case_ts ON audit_logs (firm_id, case_id, timestamp);

-- INDEX: ix_audit_logs_firm_id
CREATE INDEX ix_audit_logs_firm_id ON audit_logs (firm_id);

-- INDEX: ix_audit_logs_id
CREATE INDEX ix_audit_logs_id ON audit_logs (id);

-- INDEX: ix_audit_logs_pan
CREATE INDEX ix_audit_logs_pan ON audit_logs (pan);

-- INDEX: ix_audit_logs_timestamp
CREATE INDEX ix_audit_logs_timestamp ON audit_logs (timestamp);

-- INDEX: ix_canon_audit_firm_case
CREATE INDEX ix_canon_audit_firm_case ON canonical_field_audits (firm_id, case_id);

-- INDEX: ix_canon_case_firm_client
CREATE INDEX ix_canon_case_firm_client ON canonical_tax_cases (firm_id, client_id);

-- INDEX: ix_canon_field_firm_case
CREATE INDEX ix_canon_field_firm_case ON canonical_field_entries (firm_id, case_id);

-- INDEX: ix_canonical_field_audits_canonical_case_id
CREATE INDEX ix_canonical_field_audits_canonical_case_id ON canonical_field_audits (canonical_case_id);

-- INDEX: ix_canonical_field_audits_case_id
CREATE INDEX ix_canonical_field_audits_case_id ON canonical_field_audits (case_id);

-- INDEX: ix_canonical_field_audits_client_id
CREATE INDEX ix_canonical_field_audits_client_id ON canonical_field_audits (client_id);

-- INDEX: ix_canonical_field_audits_created_at
CREATE INDEX ix_canonical_field_audits_created_at ON canonical_field_audits (created_at);

-- INDEX: ix_canonical_field_audits_field_path
CREATE INDEX ix_canonical_field_audits_field_path ON canonical_field_audits (field_path);

-- INDEX: ix_canonical_field_audits_firm_id
CREATE INDEX ix_canonical_field_audits_firm_id ON canonical_field_audits (firm_id);

-- INDEX: ix_canonical_field_audits_id
CREATE INDEX ix_canonical_field_audits_id ON canonical_field_audits (id);

-- INDEX: ix_canonical_field_entries_canonical_case_id
CREATE INDEX ix_canonical_field_entries_canonical_case_id ON canonical_field_entries (canonical_case_id);

-- INDEX: ix_canonical_field_entries_case_id
CREATE INDEX ix_canonical_field_entries_case_id ON canonical_field_entries (case_id);

-- INDEX: ix_canonical_field_entries_client_id
CREATE INDEX ix_canonical_field_entries_client_id ON canonical_field_entries (client_id);

-- INDEX: ix_canonical_field_entries_field_path
CREATE INDEX ix_canonical_field_entries_field_path ON canonical_field_entries (field_path);

-- INDEX: ix_canonical_field_entries_firm_id
CREATE INDEX ix_canonical_field_entries_firm_id ON canonical_field_entries (firm_id);

-- INDEX: ix_canonical_field_entries_id
CREATE INDEX ix_canonical_field_entries_id ON canonical_field_entries (id);

-- INDEX: ix_canonical_field_entries_section_key
CREATE INDEX ix_canonical_field_entries_section_key ON canonical_field_entries (section_key);

-- INDEX: ix_canonical_field_entries_source_document_id
CREATE INDEX ix_canonical_field_entries_source_document_id ON canonical_field_entries (source_document_id);

-- INDEX: ix_canonical_tax_cases_case_id
CREATE UNIQUE INDEX ix_canonical_tax_cases_case_id ON canonical_tax_cases (case_id);

-- INDEX: ix_canonical_tax_cases_client_id
CREATE INDEX ix_canonical_tax_cases_client_id ON canonical_tax_cases (client_id);

-- INDEX: ix_canonical_tax_cases_client_pan
CREATE INDEX ix_canonical_tax_cases_client_pan ON canonical_tax_cases (client_pan);

-- INDEX: ix_canonical_tax_cases_filing_status
CREATE INDEX ix_canonical_tax_cases_filing_status ON canonical_tax_cases (filing_status);

-- INDEX: ix_canonical_tax_cases_firm_id
CREATE INDEX ix_canonical_tax_cases_firm_id ON canonical_tax_cases (firm_id);

-- INDEX: ix_canonical_tax_cases_id
CREATE INDEX ix_canonical_tax_cases_id ON canonical_tax_cases (id);

-- INDEX: ix_canonical_tax_cases_tax_year
CREATE INDEX ix_canonical_tax_cases_tax_year ON canonical_tax_cases (tax_year);

-- INDEX: ix_case_assignments_case_id
CREATE INDEX ix_case_assignments_case_id ON case_assignments (case_id);

-- INDEX: ix_case_assignments_client_id
CREATE INDEX ix_case_assignments_client_id ON case_assignments (client_id);

-- INDEX: ix_case_assignments_firm_id
CREATE INDEX ix_case_assignments_firm_id ON case_assignments (firm_id);

-- INDEX: ix_case_assignments_id
CREATE INDEX ix_case_assignments_id ON case_assignments (id);

-- INDEX: ix_case_assignments_user_id
CREATE INDEX ix_case_assignments_user_id ON case_assignments (user_id);

-- INDEX: ix_clarif_firm_case
CREATE INDEX ix_clarif_firm_case ON client_clarifications (firm_id, case_id);

-- INDEX: ix_client_clarifications_case_id
CREATE INDEX ix_client_clarifications_case_id ON client_clarifications (case_id);

-- INDEX: ix_client_clarifications_client_id
CREATE INDEX ix_client_clarifications_client_id ON client_clarifications (client_id);

-- INDEX: ix_client_clarifications_field_path
CREATE INDEX ix_client_clarifications_field_path ON client_clarifications (field_path);

-- INDEX: ix_client_clarifications_firm_id
CREATE INDEX ix_client_clarifications_firm_id ON client_clarifications (firm_id);

-- INDEX: ix_client_clarifications_id
CREATE INDEX ix_client_clarifications_id ON client_clarifications (id);

-- INDEX: ix_client_invitations_case_id
CREATE INDEX ix_client_invitations_case_id ON client_invitations (case_id);

-- INDEX: ix_client_invitations_client_id
CREATE INDEX ix_client_invitations_client_id ON client_invitations (client_id);

-- INDEX: ix_client_invitations_firm_id
CREATE INDEX ix_client_invitations_firm_id ON client_invitations (firm_id);

-- INDEX: ix_client_invitations_id
CREATE INDEX ix_client_invitations_id ON client_invitations (id);

-- INDEX: ix_client_invitations_token_hash
CREATE UNIQUE INDEX ix_client_invitations_token_hash ON client_invitations (token_hash);

-- INDEX: ix_docs_firm_retention
CREATE INDEX ix_docs_firm_retention ON uploaded_documents (firm_id, retention_until, legal_hold);

-- INDEX: ix_document_versions_case_id
CREATE INDEX ix_document_versions_case_id ON document_versions (case_id);

-- INDEX: ix_document_versions_client_id
CREATE INDEX ix_document_versions_client_id ON document_versions (client_id);

-- INDEX: ix_document_versions_created_at
CREATE INDEX ix_document_versions_created_at ON document_versions (created_at);

-- INDEX: ix_document_versions_document_id
CREATE INDEX ix_document_versions_document_id ON document_versions (document_id);

-- INDEX: ix_document_versions_file_hash_sha256
CREATE INDEX ix_document_versions_file_hash_sha256 ON document_versions (file_hash_sha256);

-- INDEX: ix_document_versions_firm_id
CREATE INDEX ix_document_versions_firm_id ON document_versions (firm_id);

-- INDEX: ix_document_versions_id
CREATE INDEX ix_document_versions_id ON document_versions (id);

-- INDEX: ix_document_versions_parent_document_id
CREATE INDEX ix_document_versions_parent_document_id ON document_versions (parent_document_id);

-- INDEX: ix_dpdp_consents_case_id
CREATE INDEX ix_dpdp_consents_case_id ON dpdp_consents (case_id);

-- INDEX: ix_dpdp_consents_client_id
CREATE INDEX ix_dpdp_consents_client_id ON dpdp_consents (client_id);

-- INDEX: ix_dpdp_consents_firm_id
CREATE INDEX ix_dpdp_consents_firm_id ON dpdp_consents (firm_id);

-- INDEX: ix_dpdp_consents_id
CREATE INDEX ix_dpdp_consents_id ON dpdp_consents (id);

-- INDEX: ix_dpdp_consents_pan
CREATE INDEX ix_dpdp_consents_pan ON dpdp_consents (pan);

-- INDEX: ix_extraction_jobs_case_id
CREATE INDEX ix_extraction_jobs_case_id ON extraction_jobs (case_id);

-- INDEX: ix_extraction_jobs_client_id
CREATE INDEX ix_extraction_jobs_client_id ON extraction_jobs (client_id);

-- INDEX: ix_extraction_jobs_document_id
CREATE INDEX ix_extraction_jobs_document_id ON extraction_jobs (document_id);

-- INDEX: ix_extraction_jobs_firm_id
CREATE INDEX ix_extraction_jobs_firm_id ON extraction_jobs (firm_id);

-- INDEX: ix_extraction_jobs_id
CREATE INDEX ix_extraction_jobs_id ON extraction_jobs (id);

-- INDEX: ix_filing_acknowledgements_acknowledgement_number
CREATE UNIQUE INDEX ix_filing_acknowledgements_acknowledgement_number ON filing_acknowledgements (acknowledgement_number);

-- INDEX: ix_filing_acknowledgements_case_id
CREATE INDEX ix_filing_acknowledgements_case_id ON filing_acknowledgements (case_id);

-- INDEX: ix_filing_acknowledgements_client_id
CREATE INDEX ix_filing_acknowledgements_client_id ON filing_acknowledgements (client_id);

-- INDEX: ix_filing_acknowledgements_client_pan
CREATE INDEX ix_filing_acknowledgements_client_pan ON filing_acknowledgements (client_pan);

-- INDEX: ix_filing_acknowledgements_firm_id
CREATE INDEX ix_filing_acknowledgements_firm_id ON filing_acknowledgements (firm_id);

-- INDEX: ix_filing_acknowledgements_id
CREATE INDEX ix_filing_acknowledgements_id ON filing_acknowledgements (id);

-- INDEX: ix_filing_acknowledgements_is_active
CREATE INDEX ix_filing_acknowledgements_is_active ON filing_acknowledgements (is_active);

-- INDEX: ix_filing_acknowledgements_tax_year
CREATE INDEX ix_filing_acknowledgements_tax_year ON filing_acknowledgements (tax_year);

-- INDEX: ix_filing_acks_firm_pan_ay
CREATE INDEX ix_filing_acks_firm_pan_ay ON filing_acknowledgements (firm_id, client_pan, tax_year, is_active);

-- INDEX: ix_filing_approvals_case_id
CREATE INDEX ix_filing_approvals_case_id ON filing_approvals (case_id);

-- INDEX: ix_filing_approvals_client_id
CREATE INDEX ix_filing_approvals_client_id ON filing_approvals (client_id);

-- INDEX: ix_filing_approvals_created_at
CREATE INDEX ix_filing_approvals_created_at ON filing_approvals (created_at);

-- INDEX: ix_filing_approvals_firm_case
CREATE INDEX ix_filing_approvals_firm_case ON filing_approvals (firm_id, case_id, is_active);

-- INDEX: ix_filing_approvals_firm_id
CREATE INDEX ix_filing_approvals_firm_id ON filing_approvals (firm_id);

-- INDEX: ix_filing_approvals_id
CREATE INDEX ix_filing_approvals_id ON filing_approvals (id);

-- INDEX: ix_filing_approvals_is_active
CREATE INDEX ix_filing_approvals_is_active ON filing_approvals (is_active);

-- INDEX: ix_filing_events_firm_case
CREATE INDEX ix_filing_events_firm_case ON filing_lifecycle_events (firm_id, case_id);

-- INDEX: ix_filing_lifecycle_events_case_id
CREATE INDEX ix_filing_lifecycle_events_case_id ON filing_lifecycle_events (case_id);

-- INDEX: ix_filing_lifecycle_events_client_id
CREATE INDEX ix_filing_lifecycle_events_client_id ON filing_lifecycle_events (client_id);

-- INDEX: ix_filing_lifecycle_events_created_at
CREATE INDEX ix_filing_lifecycle_events_created_at ON filing_lifecycle_events (created_at);

-- INDEX: ix_filing_lifecycle_events_firm_id
CREATE INDEX ix_filing_lifecycle_events_firm_id ON filing_lifecycle_events (firm_id);

-- INDEX: ix_filing_lifecycle_events_id
CREATE INDEX ix_filing_lifecycle_events_id ON filing_lifecycle_events (id);

-- INDEX: ix_firms_icai_frn
CREATE INDEX ix_firms_icai_frn ON firms (icai_frn);

-- INDEX: ix_firms_id
CREATE INDEX ix_firms_id ON firms (id);

-- INDEX: ix_gen_art_firm_client_case
CREATE INDEX ix_gen_art_firm_client_case ON generated_artifacts (firm_id, client_id, case_id, artifact_type, is_latest);

-- INDEX: ix_generated_artifacts_artifact_type
CREATE INDEX ix_generated_artifacts_artifact_type ON generated_artifacts (artifact_type);

-- INDEX: ix_generated_artifacts_case_id
CREATE INDEX ix_generated_artifacts_case_id ON generated_artifacts (case_id);

-- INDEX: ix_generated_artifacts_client_id
CREATE INDEX ix_generated_artifacts_client_id ON generated_artifacts (client_id);

-- INDEX: ix_generated_artifacts_created_at
CREATE INDEX ix_generated_artifacts_created_at ON generated_artifacts (created_at);

-- INDEX: ix_generated_artifacts_firm_id
CREATE INDEX ix_generated_artifacts_firm_id ON generated_artifacts (firm_id);

-- INDEX: ix_generated_artifacts_id
CREATE INDEX ix_generated_artifacts_id ON generated_artifacts (id);

-- INDEX: ix_generated_artifacts_source_document_id
CREATE INDEX ix_generated_artifacts_source_document_id ON generated_artifacts (source_document_id);

-- INDEX: ix_reconciliation_items_case_id
CREATE INDEX ix_reconciliation_items_case_id ON reconciliation_items (case_id);

-- INDEX: ix_reconciliation_items_client_id
CREATE INDEX ix_reconciliation_items_client_id ON reconciliation_items (client_id);

-- INDEX: ix_reconciliation_items_client_pan
CREATE INDEX ix_reconciliation_items_client_pan ON reconciliation_items (client_pan);

-- INDEX: ix_reconciliation_items_firm_id
CREATE INDEX ix_reconciliation_items_firm_id ON reconciliation_items (firm_id);

-- INDEX: ix_reconciliation_items_id
CREATE INDEX ix_reconciliation_items_id ON reconciliation_items (id);

-- INDEX: ix_reconciliation_items_row_key
CREATE INDEX ix_reconciliation_items_row_key ON reconciliation_items (row_key);

-- INDEX: ix_revoked_tokens_jti
CREATE INDEX ix_revoked_tokens_jti ON revoked_tokens (jti);

-- INDEX: ix_revoked_tokens_user_id
CREATE INDEX ix_revoked_tokens_user_id ON revoked_tokens (user_id);

-- INDEX: ix_tax_cases_client_id
CREATE INDEX ix_tax_cases_client_id ON tax_cases (client_id);

-- INDEX: ix_tax_cases_client_pan
CREATE INDEX ix_tax_cases_client_pan ON tax_cases (client_pan);

-- INDEX: ix_tax_cases_firm_id
CREATE INDEX ix_tax_cases_firm_id ON tax_cases (firm_id);

-- INDEX: ix_tax_cases_id
CREATE INDEX ix_tax_cases_id ON tax_cases (id);

-- INDEX: ix_tax_cases_synthetic_case_key
CREATE INDEX ix_tax_cases_synthetic_case_key ON tax_cases (synthetic_case_key);

-- INDEX: ix_tax_computations_case_id
CREATE INDEX ix_tax_computations_case_id ON tax_computations (case_id);

-- INDEX: ix_tax_computations_client_id
CREATE INDEX ix_tax_computations_client_id ON tax_computations (client_id);

-- INDEX: ix_tax_computations_client_pan
CREATE INDEX ix_tax_computations_client_pan ON tax_computations (client_pan);

-- INDEX: ix_tax_computations_firm_id
CREATE INDEX ix_tax_computations_firm_id ON tax_computations (firm_id);

-- INDEX: ix_tax_computations_id
CREATE INDEX ix_tax_computations_id ON tax_computations (id);

-- INDEX: ix_taxpayer_profiles_firm_id
CREATE INDEX ix_taxpayer_profiles_firm_id ON taxpayer_profiles (firm_id);

-- INDEX: ix_taxpayer_profiles_id
CREATE INDEX ix_taxpayer_profiles_id ON taxpayer_profiles (id);

-- INDEX: ix_taxpayer_profiles_pan
CREATE INDEX ix_taxpayer_profiles_pan ON taxpayer_profiles (pan);

-- INDEX: ix_taxpayer_profiles_synthetic_case_key
CREATE INDEX ix_taxpayer_profiles_synthetic_case_key ON taxpayer_profiles (synthetic_case_key);

-- INDEX: ix_uploaded_documents_case_id
CREATE INDEX ix_uploaded_documents_case_id ON uploaded_documents (case_id);

-- INDEX: ix_uploaded_documents_client_id
CREATE INDEX ix_uploaded_documents_client_id ON uploaded_documents (client_id);

-- INDEX: ix_uploaded_documents_client_pan
CREATE INDEX ix_uploaded_documents_client_pan ON uploaded_documents (client_pan);

-- INDEX: ix_uploaded_documents_firm_id
CREATE INDEX ix_uploaded_documents_firm_id ON uploaded_documents (firm_id);

-- INDEX: ix_uploaded_documents_id
CREATE INDEX ix_uploaded_documents_id ON uploaded_documents (id);

-- INDEX: ix_users_email
CREATE UNIQUE INDEX ix_users_email ON users (email);

-- INDEX: ix_users_firm_id
CREATE INDEX ix_users_firm_id ON users (firm_id);

-- INDEX: ix_users_id
CREATE INDEX ix_users_id ON users (id);

-- INDEX: ix_users_linked_client_id
CREATE INDEX ix_users_linked_client_id ON users (linked_client_id);

-- INDEX: uq_taxpayer_firm_pan
CREATE UNIQUE INDEX uq_taxpayer_firm_pan ON taxpayer_profiles (firm_id, pan);

-- TABLE: audit_logs
CREATE TABLE audit_logs (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64), 
	case_id VARCHAR(64), 
	timestamp DATETIME, 
	actor VARCHAR(128) NOT NULL, 
	action VARCHAR(64) NOT NULL, 
	client_name VARCHAR(128), 
	pan VARCHAR(10), 
	details TEXT NOT NULL, 
	ip_address VARCHAR(45), 
	category VARCHAR(64), 
	PRIMARY KEY (id)
);

-- TABLE: canonical_field_audits
CREATE TABLE canonical_field_audits (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	canonical_case_id VARCHAR(64) NOT NULL, 
	field_path VARCHAR(128) NOT NULL, 
	action VARCHAR(48) NOT NULL, 
	previous_value_json TEXT, 
	new_value_json TEXT, 
	actor_id VARCHAR(64) NOT NULL, 
	actor_name VARCHAR(128) NOT NULL, 
	actor_role VARCHAR(32) NOT NULL, 
	reason TEXT, 
	source_document_id VARCHAR(64), 
	source_page_number INTEGER, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id), 
	FOREIGN KEY(canonical_case_id) REFERENCES canonical_tax_cases (id)
);

-- TABLE: canonical_field_entries
CREATE TABLE canonical_field_entries (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	canonical_case_id VARCHAR(64) NOT NULL, 
	tax_year VARCHAR(16) NOT NULL, 
	statutory_version_id VARCHAR(32) NOT NULL, 
	section_key VARCHAR(64) NOT NULL, 
	field_path VARCHAR(128) NOT NULL, 
	field_label VARCHAR(160) NOT NULL, 
	value_type VARCHAR(24) NOT NULL, 
	original_value_json TEXT, 
	corrected_value_json TEXT, 
	effective_value_json TEXT, 
	source_document_id VARCHAR(64), 
	source_document_name VARCHAR(256), 
	source_page_number INTEGER, 
	source_citation_json TEXT, 
	field_status VARCHAR(32) NOT NULL, 
	corrected_by VARCHAR(128), 
	corrected_by_role VARCHAR(32), 
	correction_reason TEXT, 
	corrected_at DATETIME, 
	client_confirmed_by VARCHAR(128), 
	client_confirmed_at DATETIME, 
	verified_by VARCHAR(128), 
	verified_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_canonical_case_field UNIQUE (canonical_case_id, field_path), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id), 
	FOREIGN KEY(canonical_case_id) REFERENCES canonical_tax_cases (id)
);

-- TABLE: canonical_tax_cases
CREATE TABLE canonical_tax_cases (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	client_pan VARCHAR(10) NOT NULL, 
	tax_year VARCHAR(16) NOT NULL, 
	period_type VARCHAR(24) NOT NULL, 
	statutory_version_id VARCHAR(32) NOT NULL, 
	selected_itr_form VARCHAR(64) NOT NULL, 
	recommended_regime VARCHAR(32) NOT NULL, 
	snapshot_version INTEGER NOT NULL, 
	snapshot_hash VARCHAR(64), 
	canonical_payload_json TEXT NOT NULL, 
	filing_status VARCHAR(48) NOT NULL, 
	last_validated_snapshot_version INTEGER, 
	last_validation_passed BOOLEAN NOT NULL, 
	last_validation_report_json TEXT, 
	last_package_version VARCHAR(32), 
	last_package_checksum VARCHAR(64), 
	approved_snapshot_version INTEGER, 
	approved_snapshot_hash VARCHAR(64), 
	approved_package_checksum VARCHAR(64), 
	last_synced_at DATETIME, 
	updated_by VARCHAR(128), 
	created_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_canonical_firm_case UNIQUE (firm_id, case_id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: case_assignments
CREATE TABLE case_assignments (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	user_id VARCHAR(64) NOT NULL, 
	assignment_role VARCHAR(24) NOT NULL, 
	assigned_by VARCHAR(128), 
	assigned_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_case_user_assignment UNIQUE (case_id, user_id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

-- TABLE: client_clarifications
CREATE TABLE client_clarifications (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	field_path VARCHAR(128) NOT NULL, 
	question_title VARCHAR(200) NOT NULL, 
	question_prompt TEXT NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	requested_by VARCHAR(128) NOT NULL, 
	requested_at DATETIME, 
	client_response_text TEXT, 
	client_submitted_value_json TEXT, 
	responded_by VARCHAR(128), 
	responded_at DATETIME, 
	reviewed_by VARCHAR(128), 
	reviewed_at DATETIME, 
	ca_internal_notes TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: client_invitations
CREATE TABLE client_invitations (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64), 
	invited_email VARCHAR(160) NOT NULL, 
	client_name VARCHAR(128) NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	expires_at DATETIME NOT NULL, 
	accepted_at DATETIME, 
	created_by VARCHAR(128), 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: document_versions
CREATE TABLE document_versions (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64), 
	document_id VARCHAR(64) NOT NULL, 
	parent_document_id VARCHAR(64), 
	version_number INTEGER NOT NULL, 
	category VARCHAR(64) NOT NULL, 
	original_filename VARCHAR(256) NOT NULL, 
	sanitized_filename VARCHAR(256) NOT NULL, 
	file_hash_sha256 VARCHAR(64) NOT NULL, 
	file_size_bytes INTEGER NOT NULL, 
	storage_path VARCHAR(512) NOT NULL, 
	is_latest BOOLEAN NOT NULL, 
	uploaded_by VARCHAR(128), 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id), 
	FOREIGN KEY(document_id) REFERENCES uploaded_documents (id)
);

-- TABLE: dpdp_consents
CREATE TABLE dpdp_consents (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64), 
	client_id VARCHAR(64), 
	case_id VARCHAR(64), 
	pan VARCHAR(10) NOT NULL, 
	client_name VARCHAR(128) NOT NULL, 
	purpose TEXT NOT NULL, 
	granted_at VARCHAR(32) NOT NULL, 
	expires_at VARCHAR(32), 
	ip_address VARCHAR(45), 
	status VARCHAR(32), 
	verification_mode VARCHAR(32), 
	token_hash VARCHAR(64), 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id)
);

-- TABLE: extraction_jobs
CREATE TABLE extraction_jobs (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64), 
	case_id VARCHAR(64), 
	document_id VARCHAR(64) NOT NULL, 
	extraction_engine VARCHAR(64) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	evidence_score FLOAT, 
	page_count INTEGER NOT NULL, 
	extracted_json_path VARCHAR(512), 
	error_detail TEXT, 
	started_at DATETIME, 
	completed_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id), 
	FOREIGN KEY(document_id) REFERENCES uploaded_documents (id)
);

-- TABLE: filing_acknowledgements
CREATE TABLE filing_acknowledgements (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	client_pan VARCHAR(10) NOT NULL, 
	tax_year VARCHAR(16) NOT NULL, 
	selected_itr_form VARCHAR(64) NOT NULL, 
	snapshot_version INTEGER NOT NULL, 
	package_checksum VARCHAR(64) NOT NULL, 
	acknowledgement_number VARCHAR(32) NOT NULL, 
	submission_date VARCHAR(24) NOT NULL, 
	submission_mode VARCHAR(48) NOT NULL, 
	filing_type VARCHAR(32) NOT NULL, 
	verification_status VARCHAR(32) NOT NULL, 
	verification_mode VARCHAR(48), 
	verification_date VARCHAR(24), 
	verification_deadline_date VARCHAR(24), 
	transaction_id VARCHAR(64), 
	verified_by VARCHAR(128), 
	verified_by_id VARCHAR(64), 
	portal_outcome_confirmed BOOLEAN NOT NULL, 
	condonation_requested_at VARCHAR(32), 
	condonation_reason TEXT, 
	condonation_decision VARCHAR(32), 
	condonation_decision_date VARCHAR(24), 
	condonation_evidence_ref VARCHAR(128), 
	late_filing_consequences TEXT, 
	evidence_source VARCHAR(64), 
	reviewed_by VARCHAR(128), 
	reviewed_at VARCHAR(32), 
	evidence_checksum VARCHAR(64), 
	pdf_cross_check_json TEXT, 
	defect_notice_ref VARCHAR(64), 
	verification_remarks TEXT, 
	itrv_file_name VARCHAR(256), 
	itrv_file_sha256 VARCHAR(64), 
	itrv_file_size INTEGER, 
	itrv_storage_path TEXT, 
	storage_encrypted BOOLEAN, 
	retention_until DATETIME, 
	legal_hold BOOLEAN, 
	is_active BOOLEAN NOT NULL, 
	recorded_by VARCHAR(128) NOT NULL, 
	recorded_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: filing_approvals
CREATE TABLE filing_approvals (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	tax_year VARCHAR(16) NOT NULL, 
	selected_itr_form VARCHAR(64) NOT NULL, 
	snapshot_version INTEGER NOT NULL, 
	snapshot_hash VARCHAR(64) NOT NULL, 
	package_version VARCHAR(32) NOT NULL, 
	package_checksum VARCHAR(64) NOT NULL, 
	official_schema_version VARCHAR(64) NOT NULL, 
	official_schema_verified BOOLEAN NOT NULL, 
	action VARCHAR(32) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	actor_name VARCHAR(128) NOT NULL, 
	actor_role VARCHAR(32) NOT NULL, 
	remarks TEXT NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	invalidated_at DATETIME, 
	invalidation_reason TEXT, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: filing_lifecycle_events
CREATE TABLE filing_lifecycle_events (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	from_status VARCHAR(48) NOT NULL, 
	to_status VARCHAR(48) NOT NULL, 
	snapshot_version INTEGER, 
	snapshot_hash VARCHAR(64), 
	package_checksum VARCHAR(64), 
	actor_id VARCHAR(64) NOT NULL, 
	actor_name VARCHAR(128) NOT NULL, 
	actor_role VARCHAR(32) NOT NULL, 
	remarks TEXT, 
	metadata_json TEXT, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: firms
CREATE TABLE firms (
	id VARCHAR(64) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	icai_frn VARCHAR(32), 
	pan VARCHAR(10), 
	head_office_address TEXT, 
	retention_policy_json TEXT, 
	is_active BOOLEAN NOT NULL, 
	created_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id)
);

-- TABLE: generated_artifacts
CREATE TABLE generated_artifacts (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64), 
	source_document_id VARCHAR(64), 
	artifact_type VARCHAR(64) NOT NULL, 
	stage_folder VARCHAR(64) NOT NULL, 
	filename VARCHAR(256) NOT NULL, 
	storage_path VARCHAR(512) NOT NULL, 
	sha256 VARCHAR(64) NOT NULL, 
	size_bytes INTEGER NOT NULL, 
	created_by VARCHAR(128), 
	created_at DATETIME, version_number INTEGER DEFAULT 1, is_latest BOOLEAN DEFAULT 1, is_reviewed_snapshot BOOLEAN DEFAULT 0, review_locked BOOLEAN DEFAULT 0, supersedes_artifact_id VARCHAR(64), canonical_snapshot_version INTEGER, canonical_snapshot_hash VARCHAR(64), 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id), 
	FOREIGN KEY(case_id) REFERENCES tax_cases (id)
);

-- TABLE: reconciliation_items
CREATE TABLE reconciliation_items (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64), 
	client_id VARCHAR(64), 
	case_id VARCHAR(64), 
	client_pan VARCHAR(10) NOT NULL, 
	row_key VARCHAR(64), 
	category VARCHAR(64), 
	source_a VARCHAR(64) NOT NULL, 
	source_b VARCHAR(64) NOT NULL, 
	field_name VARCHAR(128) NOT NULL, 
	amount_a FLOAT, 
	amount_b FLOAT, 
	ais_value FLOAT, 
	variance FLOAT, 
	status VARCHAR(32), 
	match_status VARCHAR(32), 
	notice_risk VARCHAR(16), 
	statutory_rule TEXT, 
	explanation TEXT, 
	resolution_action VARCHAR(64), 
	resolved_value FLOAT, 
	ca_notes TEXT, 
	is_accepted BOOLEAN, 
	resolved_by VARCHAR(128), 
	resolved_at VARCHAR(64), 
	source_citations_json TEXT, 
	original_values_json TEXT, 
	corrections_applied_json TEXT, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id)
);

-- TABLE: revoked_tokens
CREATE TABLE revoked_tokens (
	jti VARCHAR(64) NOT NULL, 
	user_id VARCHAR(64) NOT NULL, 
	revoked_at DATETIME, 
	expires_at INTEGER NOT NULL, 
	PRIMARY KEY (jti)
);

-- TABLE: schema_migrations
CREATE TABLE schema_migrations (version VARCHAR(64) PRIMARY KEY, description TEXT NOT NULL, applied_at VARCHAR(64) NOT NULL);

-- TABLE: tax_cases
CREATE TABLE tax_cases (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	client_id VARCHAR(64) NOT NULL, 
	client_pan VARCHAR(16) NOT NULL, 
	assessment_year VARCHAR(16) NOT NULL, 
	period_type VARCHAR(24) NOT NULL, 
	statutory_version_id VARCHAR(32) NOT NULL, 
	selected_itr_form VARCHAR(64), 
	workflow_status VARCHAR(32), 
	ca_review_status VARCHAR(32), 
	is_locked BOOLEAN, 
	is_synthetic_demo BOOLEAN NOT NULL, 
	synthetic_case_key VARCHAR(64), 
	assigned_partner_id VARCHAR(64), 
	assigned_staff_id VARCHAR(64), 
	created_at DATETIME, 
	updated_at DATETIME, storage_case_path VARCHAR(512), 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id)
);

-- TABLE: tax_computations
CREATE TABLE tax_computations (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64), 
	client_id VARCHAR(64), 
	case_id VARCHAR(64), 
	client_pan VARCHAR(10) NOT NULL, 
	ay VARCHAR(16), 
	gross_total_income FLOAT, 
	old_regime_tax FLOAT, 
	new_regime_tax FLOAT, 
	recommended_regime VARCHAR(32), 
	tds_credits FLOAT, 
	refund_due FLOAT, 
	balance_payable FLOAT, 
	computation_json TEXT, 
	data_source VARCHAR(64), 
	validation_status VARCHAR(32), 
	validation_gate_json TEXT, 
	selected_itr_form VARCHAR(64), 
	itr_selection_json TEXT, 
	filing_package_json TEXT, 
	ca_review_status VARCHAR(32), 
	ca_return_reason TEXT, 
	is_ca_approved BOOLEAN, 
	ca_approver VARCHAR(128), 
	ca_sign_off_hash VARCHAR(64), 
	ca_notes TEXT, 
	approved_at DATETIME, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id)
);

-- TABLE: taxpayer_profiles
CREATE TABLE taxpayer_profiles (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	pan VARCHAR(10) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	legal_type VARCHAR(32), 
	occupation_profile VARCHAR(32), 
	residential_status VARCHAR(32), 
	dob_or_doi VARCHAR(32), 
	father_name VARCHAR(128), 
	address_line TEXT, 
	city VARCHAR(64), 
	state_code VARCHAR(8), 
	pin_code VARCHAR(12), 
	category VARCHAR(128) NOT NULL, 
	tier VARCHAR(32), 
	recommended_itr VARCHAR(64), 
	email VARCHAR(128), 
	mobile VARCHAR(20), 
	employer_or_trade_name VARCHAR(128), 
	tan VARCHAR(10), 
	karta_name VARCHAR(128), 
	karta_pan VARCHAR(10), 
	huf_deed_date VARCHAR(32), 
	entity_reg_no VARCHAR(64), 
	registered_office_address TEXT, 
	responsible_person_name VARCHAR(128), 
	responsible_person_pan VARCHAR(10), 
	responsible_person_designation VARCHAR(64), 
	discovery_json TEXT, 
	bank_account_no VARCHAR(32), 
	bank_ifsc VARCHAR(16), 
	bank_name VARCHAR(64), 
	bank_account_type VARCHAR(16), 
	status VARCHAR(32), 
	is_synthetic_demo BOOLEAN NOT NULL, 
	synthetic_case_key VARCHAR(64), 
	created_at DATETIME, 
	updated_at DATETIME, storage_folder_slug VARCHAR(192), storage_folder_path VARCHAR(512), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_taxpayer_firm_pan UNIQUE (firm_id, pan), 
	FOREIGN KEY(firm_id) REFERENCES firms (id)
);

-- TABLE: uploaded_documents
CREATE TABLE uploaded_documents (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64), 
	client_id VARCHAR(64), 
	client_pan VARCHAR(10) NOT NULL, 
	case_id VARCHAR(64), 
	assessment_year VARCHAR(16), 
	filename VARCHAR(256) NOT NULL, 
	category VARCHAR(64) NOT NULL, 
	checklist_item_ids_json TEXT, 
	page_count INTEGER, 
	status VARCHAR(32), 
	processing_status VARCHAR(32), 
	ca_review_status VARCHAR(32), 
	file_hash_sha256 VARCHAR(64), 
	file_size_bytes INTEGER, 
	file_type VARCHAR(64), 
	storage_path VARCHAR(512), 
	storage_encrypted BOOLEAN, 
	retention_until DATETIME, 
	legal_hold BOOLEAN, 
	archived_at DATETIME, 
	review_notes TEXT, 
	waive_reason TEXT, 
	extracted_data_json TEXT, 
	citations_json TEXT, 
	corrected_fields_json TEXT, 
	extraction_engine VARCHAR(32), 
	evidence_score FLOAT, 
	ocr_confidence FLOAT, 
	uploaded_at DATETIME, original_filename VARCHAR(256), version_number INTEGER DEFAULT 1, parent_document_id VARCHAR(64), is_latest_version BOOLEAN DEFAULT 1, is_duplicate BOOLEAN DEFAULT 0, duplicate_of_doc_id VARCHAR(64), extracted_json_path VARCHAR(512), 
	PRIMARY KEY (id), 
	FOREIGN KEY(client_id) REFERENCES taxpayer_profiles (id)
);

-- TABLE: users
CREATE TABLE users (
	id VARCHAR(64) NOT NULL, 
	firm_id VARCHAR(64) NOT NULL, 
	email VARCHAR(160) NOT NULL, 
	full_name VARCHAR(128) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	icai_membership_no VARCHAR(64), 
	phone VARCHAR(24), 
	linked_client_id VARCHAR(64), 
	is_active BOOLEAN NOT NULL, 
	created_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(firm_id) REFERENCES firms (id), 
	FOREIGN KEY(linked_client_id) REFERENCES taxpayer_profiles (id)
);
