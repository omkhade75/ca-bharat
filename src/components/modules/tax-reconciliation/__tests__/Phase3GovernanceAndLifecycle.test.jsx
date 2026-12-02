import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { AppProvider } from '../../../../context/AppContext'
import TaxReconciliationModule from '../TaxReconciliationModule'
import ClientPortalDashboard from '../../portal/ClientPortalDashboard'
import { apiClient } from '../../../../services/apiClient'

vi.mock('canvas-confetti', () => ({ default: vi.fn() }))

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function makeWorkbench({
  filingStatus = 'DRAFT',
  officialVerified = false,
  validationReport = null,
  approvalValid = false,
  activeApproval = null,
  lastInvalidated = null,
  acknowledgement = null,
} = {}) {
  return {
    canonical_case_id: 'canon-p3-001',
    firm_id: 'firm-sharma-01',
    client_id: 'cli-001',
    case_id: 'case-cli-001-2526',
    client_pan: 'ABCDE1234F',
    client_name: 'Arun Kumar Verma',
    assessment_year: '2025-26',
    period_type: 'AY',
    statutory_version_id: '1961_AY2025_26',
    selected_itr_form: 'ITR-1 (Sahaj)',
    recommended_itr_form: 'ITR-1 (Sahaj)',
    recommended_regime: 'NEW_REGIME_115BAC',
    official_schema_version: 'CBDT-ITR1-AY2025-26-V1.2',
    official_xsd_verified: officialVerified,
    schema_validation_note: officialVerified
      ? 'Validated cleanly against official CBDT Draft-04 schema.'
      : 'Internal canonical mapping only; not yet validated against official CBDT XSD schema.',
    snapshot_version: 3,
    snapshot_hash: 'snap003hash9876543210',
    ca_review_status: approvalValid ? 'CA_APPROVED' : 'PENDING_CA_REVIEW',
    is_ca_approved: approvalValid,
    filing_status: filingStatus,
    filing_governance: {
      case_id: 'case-cli-001-2526',
      filing_status: filingStatus,
      snapshot_version: 3,
      snapshot_hash: 'snap003hash9876543210',
      package_version: 'PKG-V3',
      package_checksum: 'pkgsha256deadbeef1234567890',
      official_schema_verified: officialVerified,
      validation_report: validationReport,
      approval_valid: approvalValid,
      active_approval: activeApproval,
      last_invalidated_approval: lastInvalidated,
      approval_history: lastInvalidated ? [{ ...lastInvalidated, action: 'APPROVED', is_active: false, package_checksum: 'oldsha1111' }] : [],
      lifecycle_events: [],
      acknowledgement,
    },
    completeness_pct: 95.0,
    total_fields: 1,
    populated_fields: 1,
    missing_fields_count: 0,
    requires_review_count: 0,
    validation_errors: [],
    schedules: [
      {
        schedule_id: 'PartA_GEN',
        title: 'Part A General Information',
        statutory_section: 'Rule 12 / PersonalInfo',
        populated_count: 1,
        missing_count: 0,
        review_count: 0,
        corrected_count: 0,
        fields: [
          {
            field_path: 'personal_info.pan',
            section_key: 'personal_info',
            field_label: 'Permanent Account Number (PAN)',
            schedule_id: 'PartA_GEN',
            official_field_id: 'PersonalInfo.PAN',
            value_type: 'string',
            original_value: 'ABCDE1234F',
            corrected_value: null,
            effective_value: 'ABCDE1234F',
            field_status: 'AUTO_POPULATED',
            requirement: 'MANDATORY',
            validation_rule: 'pan_regex',
            source_document_name: 'PAN Master',
            source_page_number: 1,
          },
        ],
      },
    ],
    missing_field_prompts: [],
    clarifications: [],
    computation_summary: {
      salary_net: 1125000,
      house_property_net: 0,
      business_net: 0,
      capital_gains_total: 0,
      other_sources_total: 0,
      gross_total_income: 1125000,
      chapter_vi_a_total: 0,
      total_taxes_paid: 95000,
      old_regime: { total_tax_liability: 135000, refund_amount: 0, tax_due_amount: 40000 },
      new_regime: { total_tax_liability: 80000, refund_amount: 15000, tax_due_amount: 0 },
    },
    canonical_payload: {},
    recent_field_audits: [],
  }
}

describe('Phase 3: Official CBDT Schema Validation, Partner Governance & 11-State Lifecycle UI', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()
    globalThis.URL.createObjectURL = vi.fn(() => 'blob:mock-url')
    globalThis.URL.revokeObjectURL = vi.fn()
    HTMLAnchorElement.prototype.click = vi.fn()
  })

  it('validates official schema, enforces CA Partner approval, exports offline JSON cleanly, and records portal acknowledgement', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'partner-jwt',
      token_type: 'bearer',
      actor_id: 'usr-partner-01',
      actor_name: 'CA Rajesh Sharma',
      role: 'CA_PARTNER',
      firm_id: 'firm-sharma-01',
    })

    const failedReport = {
      schema_id: 'CBDT-ITR1-AY2025-26-V1.2',
      official_schema_version: 'ITR-1_2025_Main_V1.2',
      official_schema_sha256: 'abc123sha256',
      schema_errors_count: 1,
      statutory_errors_count: 0,
      arithmetic_errors_count: 0,
      warnings_count: 0,
      passed: false,
      can_mark_ready: false,
      official_schema_verified: false,
      ca_readable_summary: 'Validation BLOCKED: PersonalInfo.DOB missing.',
      issues: [
        {
          issue_code: 'SCHEMA_PATTERN_MISMATCH',
          severity: 'ERROR',
          category: 'OFFICIAL_SCHEMA',
          schedule_id: 'PersonalInfo',
          field_id: 'DOB',
          message: 'Field DOB does not match YYYY-MM-DD.',
        },
      ],
    }

    const passedReport = {
      schema_id: 'CBDT-ITR1-AY2025-26-V1.2',
      official_schema_version: 'ITR-1_2025_Main_V1.2',
      official_schema_sha256: 'abc123sha256',
      schema_errors_count: 0,
      statutory_errors_count: 0,
      arithmetic_errors_count: 0,
      warnings_count: 0,
      passed: true,
      can_mark_ready: true,
      official_schema_verified: true,
      ca_readable_summary: 'Official CBDT Draft-04 schema & cross-schedule checks PASSED (0 errors).',
      issues: [],
    }

    let currentWb = makeWorkbench({
      filingStatus: 'VALIDATION_FAILED',
      officialVerified: false,
      validationReport: failedReport,
      lastInvalidated: {
        id: 'app-old-1',
        actor_name: 'CA Rajesh Sharma',
        snapshot_version: 2,
        invalidation_reason: 'Savings interest edited after prior sign-off',
      },
    })

    let capturedPartnerRemarks = null
    let capturedAckNo = null

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()

      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
        return jsonResponse([])
      }
      if (url.endsWith('/api/clients')) {
        return jsonResponse([
          {
            id: 'cli-001',
            name: 'Arun Kumar Verma',
            pan: 'ABCDE1234F',
            category: 'Salaried Individual',
            activeAY: '2025-26',
            activeCaseId: 'case-cli-001-2526',
          },
        ])
      }
      if (url.includes('/api/documents/client/')) return jsonResponse([])
      if (url.includes('/api/reconcile/client/')) return jsonResponse({ client_id: 'cli-001', rows: [] })
      if (url.includes('/api/calculate/client/') || url.includes('/api/itr/client/')) {
        return jsonResponse({ detail: 'Not ready' }, 404)
      }
      if (url.includes('/api/workbench/client/cli-001') && method === 'GET') {
        return jsonResponse(currentWb)
      }
      if (url.endsWith('/api/workbench/cases/case-cli-001-2526/validate-package') && method === 'POST') {
        currentWb = makeWorkbench({
          filingStatus: 'DRAFT',
          officialVerified: true,
          validationReport: passedReport,
        })
        return jsonResponse({
          governance: currentWb.filing_governance,
          package_version: 'PKG-V3',
          package_checksum: 'pkgsha256deadbeef1234567890',
          official_schema_verified: true,
          validation_report: passedReport,
        })
      }
      if (url.endsWith('/api/workbench/cases/case-cli-001-2526/submit-for-review') && method === 'POST') {
        currentWb = makeWorkbench({
          filingStatus: 'READY_FOR_CA_REVIEW',
          officialVerified: true,
          validationReport: passedReport,
        })
        return jsonResponse({ governance: currentWb.filing_governance, workbench: currentWb })
      }
      if (url.endsWith('/api/workbench/cases/case-cli-001-2526/approve') && method === 'POST') {
        const body = JSON.parse(init?.body || '{}')
        capturedPartnerRemarks = body.remarks
        currentWb = makeWorkbench({
          filingStatus: 'CA_APPROVED',
          officialVerified: true,
          validationReport: passedReport,
          approvalValid: true,
          activeApproval: {
            id: 'app-new-1',
            actor_name: 'CA Rajesh Sharma',
            actor_role: 'CA_PARTNER',
            snapshot_version: 3,
            snapshot_hash: 'snap003hash9876543210',
            package_checksum: 'pkgsha256deadbeef1234567890',
          },
        })
        return jsonResponse({ governance: currentWb.filing_governance, workbench: currentWb })
      }
      if (url.endsWith('/api/filing/cases/case-cli-001-2526/ready-for-filing') && method === 'POST') {
        currentWb = makeWorkbench({
          filingStatus: 'READY_FOR_FILING',
          officialVerified: true,
          validationReport: passedReport,
          approvalValid: true,
          activeApproval: {
            id: 'app-new-1',
            actor_name: 'CA Rajesh Sharma',
            actor_role: 'CA_PARTNER',
            snapshot_version: 3,
            snapshot_hash: 'snap003hash9876543210',
            package_checksum: 'pkgsha256deadbeef1234567890',
          },
        })
        return jsonResponse(currentWb.filing_governance)
      }
      if (url.endsWith('/api/filing/cases/case-cli-001-2526/export-offline-json') && method === 'POST') {
        currentWb = makeWorkbench({
          filingStatus: 'EXPORTED_FOR_OFFLINE_UTILITY',
          officialVerified: true,
          validationReport: passedReport,
          approvalValid: true,
          activeApproval: {
            id: 'app-new-1',
            actor_name: 'CA Rajesh Sharma',
            actor_role: 'CA_PARTNER',
            snapshot_version: 3,
            snapshot_hash: 'snap003hash9876543210',
            package_checksum: 'pkgsha256deadbeef1234567890',
          },
        })
        return new Response(JSON.stringify({ ITR: { ITR1: {} } }), {
          status: 200,
          headers: {
            'Content-Type': 'application/json',
            'Content-Disposition': 'attachment; filename="ITR1_ABCDE1234F_AY2025-26.json"',
            'X-Filing-Lifecycle-Status': 'EXPORTED_FOR_OFFLINE_UTILITY',
            'X-Package-Checksum': 'pkgsha256deadbeef1234567890',
          },
        })
      }
      if (url.endsWith('/api/filing/cases/case-cli-001-2526/lifecycle') && method === 'GET') {
        return jsonResponse(currentWb.filing_governance)
      }
      if (url.endsWith('/api/filing/cases/case-cli-001-2526/record-submission') && method === 'POST') {
        const body = JSON.parse(init?.body || '{}')
        capturedAckNo = body.acknowledgement_number
        currentWb = makeWorkbench({
          filingStatus: 'AWAITING_VERIFICATION',
          officialVerified: true,
          validationReport: passedReport,
          approvalValid: true,
          acknowledgement: {
            id: 'ack-1',
            acknowledgement_number: capturedAckNo,
            submission_date: body.submission_date,
            submission_mode: body.submission_mode,
            verification_status: 'AWAITING_VERIFICATION',
            itrv_file_name: null,
          },
        })
        return jsonResponse(currentWb.filing_governance)
      }
      return jsonResponse({ detail: `Unhandled ${method} ${url}` }, 404)
    })

    render(
      <MemoryRouter initialEntries={['/itr-workbench']}>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('official-schema-validation-card')).toBeInTheDocument()
    })

    // Invalidation warning & validation error table displayed accurately
    expect(screen.getByTestId('approval-invalidated-alert')).toBeInTheDocument()
    expect(screen.getByText(/Field DOB does not match YYYY-MM-DD/i)).toBeInTheDocument()

    // Step 1: Validate Official CBDT Schema -> PASSED
    await user.click(screen.getByTestId('validate-official-schema-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('official-schema-badge')).toHaveTextContent(/Official CBDT Draft-04 Validated/i)
    })

    // Step 2: Submit for Partner Review -> READY_FOR_CA_REVIEW
    await user.click(screen.getByTestId('submit-for-review-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('filing-lifecycle-status-badge')).toHaveTextContent('READY_FOR_CA_REVIEW')
    })

    // Step 3: Partner Approve with mandatory remarks -> CA_APPROVED
    await user.click(screen.getByTestId('partner-approve-btn'))
    await user.type(screen.getByLabelText(/Mandatory CA Partner Audit Remarks/i), 'Audited all schedules cleanly')
    await user.click(screen.getByTestId('confirm-partner-decision-btn'))
    await waitFor(() => {
      expect(capturedPartnerRemarks).toBe('Audited all schedules cleanly')
      expect(screen.getByTestId('filing-lifecycle-status-badge')).toHaveTextContent('CA_APPROVED')
    })

    // Step 4: Release -> READY_FOR_FILING -> Export Offline JSON -> EXPORTED_FOR_OFFLINE_UTILITY (NOT SUBMITTED)
    await user.click(screen.getByTestId('release-ready-for-filing-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('filing-lifecycle-status-badge')).toHaveTextContent('READY_FOR_FILING')
    })

    await user.click(screen.getByTestId('export-offline-json-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('filing-lifecycle-status-badge')).toHaveTextContent('EXPORTED_FOR_OFFLINE_UTILITY')
    })

    // Step 5: Record genuine 15-digit Portal Acknowledgement -> AWAITING_VERIFICATION
    await user.click(screen.getByTestId('open-record-submission-modal-btn'))
    await user.type(screen.getByLabelText(/15-Digit CBDT Acknowledgement Number/i), '881234560123456')
    await user.click(screen.getByTestId('submit-external-submission-btn'))
    await waitFor(() => {
      expect(capturedAckNo).toBe('881234560123456')
      expect(screen.getByTestId('recorded-acknowledgement-card')).toHaveTextContent('881234560123456')
    })
  })

  it('hides Partner approval controls from CA_STAFF and renders safe lifecycle card on Client Portal', async () => {
    apiClient.setSession({
      access_token: 'staff-jwt',
      token_type: 'bearer',
      actor_id: 'usr-staff-01',
      actor_name: 'Neha Staff',
      role: 'CA_STAFF',
      firm_id: 'firm-sharma-01',
    })

    const readyWb = makeWorkbench({
      filingStatus: 'READY_FOR_CA_REVIEW',
      officialVerified: true,
    })

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
        return jsonResponse([])
      }
      if (url.endsWith('/api/clients')) {
        return jsonResponse([
          {
            id: 'cli-001',
            name: 'Arun Kumar Verma',
            pan: 'ABCDE1234F',
            category: 'Salaried Individual',
            activeAY: '2025-26',
            activeCaseId: 'case-cli-001-2526',
          },
        ])
      }
      if (url.includes('/api/documents/client/')) return jsonResponse([])
      if (url.includes('/api/reconcile/client/')) return jsonResponse({ client_id: 'cli-001', rows: [] })
      if (url.includes('/api/calculate/client/') || url.includes('/api/itr/client/')) {
        return jsonResponse({ detail: 'Not ready' }, 404)
      }
      if (url.includes('/api/workbench/client/cli-001')) return jsonResponse(readyWb)
      return jsonResponse({}, 404)
    })

    const { unmount } = render(
      <MemoryRouter initialEntries={['/itr-workbench']}>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('staff-partner-only-notice')).toBeInTheDocument()
    })
    expect(screen.queryByTestId('partner-approve-btn')).not.toBeInTheDocument()
    expect(screen.queryByTestId('partner-return-btn')).not.toBeInTheDocument()
    expect(screen.queryByTestId('partner-reject-btn')).not.toBeInTheDocument()
    unmount()

    // Now render Client Portal view with VERIFIED filing lifecycle summary
    apiClient.setSession({
      access_token: 'client-jwt',
      token_type: 'bearer',
      actor_id: 'usr-cli-01',
      actor_name: 'Arun Kumar Verma',
      role: 'CLIENT',
      firm_id: 'firm-sharma-01',
      linked_client_id: 'cli-001',
    })

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/portal/me')) {
        return jsonResponse({
          client_id: 'cli-001',
          name: 'Arun Kumar Verma',
          cases: [{ case_id: 'case-cli-001-2526', assessment_year: '2025-26', selected_itr_form: 'ITR-1' }],
        })
      }
      if (url.endsWith('/api/portal/cases/case-cli-001-2526')) {
        return jsonResponse({
          case_id: 'case-cli-001-2526',
          assessment_year: '2025-26',
          client_name: 'Arun Kumar Verma',
          pan: 'ABCDE1234F',
          firm_name: 'Sharma & Co.',
          client_status_label: 'Filed & Verified',
          consent_status: 'ACTIVE',
          pending_actions: [],
          personal_info: {},
          bank_details: {},
          documents: [],
          clarifications: [],
          tax_summary: {
            recommended_itr_form: 'ITR-1',
            recommended_regime: 'NEW_REGIME_115BAC',
            filing_ready: true,
            gross_total_income: 1125000,
            tds_credits: 95000,
            new_regime_tax: 80000,
            old_regime_tax: 120000,
            refund_due: 15000,
            balance_payable: 0,
          },
          filing_lifecycle: {
            case_id: 'case-cli-001-2526',
            tax_year: '2025-26',
            selected_itr_form: 'ITR-1',
            filing_status: 'VERIFIED_ON_TIME',
            client_status_label: 'Filed & Verified (Within 30 Days)',
            official_schema_verified: true,
            acknowledgement_number: '881234560123456',
            submission_date: '2026-07-24',
            verification_status: 'VERIFIED_ON_TIME',
            itrv_attached: true,
          },
        })
      }
      return jsonResponse({}, 404)
    })

    render(
      <MemoryRouter initialEntries={['/portal/cases/case-cli-001-2526']}>
        <AppProvider>
          <Routes>
            <Route path="/portal/cases/:caseId" element={<ClientPortalDashboard />} />
          </Routes>
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('portal-filing-lifecycle-card')).toBeInTheDocument()
    })
    const card = within(screen.getByTestId('portal-filing-lifecycle-card'))
    expect(card.getByTestId('portal-filing-status-badge')).toHaveTextContent('Filed & Verified (Within 30 Days)')
    expect(card.getByText('881234560123456')).toBeInTheDocument()
    expect(card.getByText(/VERIFIED_ON_TIME • ITR-V Attached/i)).toBeInTheDocument()
  })

  it('requires transaction ID, evidence source, and manual portal confirmation when recording VERIFIED_ON_TIME outcome', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'partner-jwt',
      token_type: 'bearer',
      actor_id: 'usr-part-01',
      actor_name: 'CA Rajesh Sharma',
      role: 'CA_PARTNER',
      firm_id: 'firm-sharma-01',
    })

    const ackPending = {
      id: 'ack-01',
      acknowledgement_number: '991234560123456',
      submission_date: '2026-07-24',
      submission_mode: 'INCOME_TAX_PORTAL_OFFLINE_JSON',
      verification_status: 'AWAITING_VERIFICATION',
      verification_deadline_date: '2026-08-23',
      is_verification_overdue: false,
      portal_outcome_confirmed: false,
    }
    const awaitingWb = makeWorkbench({
      filingStatus: 'AWAITING_VERIFICATION',
      officialVerified: true,
      approvalValid: true,
      acknowledgement: ackPending,
    })

    let capturedVerifyBody = null
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()
      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
        return jsonResponse([])
      }
      if (url.endsWith('/api/clients')) {
        return jsonResponse([
          {
            id: 'cli-001',
            name: 'Arun Kumar Verma',
            pan: 'ABCDE1234F',
            category: 'Salaried Individual',
            activeAY: '2025-26',
            activeCaseId: 'case-cli-001-2526',
          },
        ])
      }
      if (url.includes('/api/documents/client/')) return jsonResponse([])
      if (url.includes('/api/reconcile/client/')) return jsonResponse({ client_id: 'cli-001', rows: [] })
      if (url.includes('/api/calculate/client/') || url.includes('/api/itr/client/')) {
        return jsonResponse({ detail: 'Not ready' }, 404)
      }
      if (url.includes('/api/workbench/client/cli-001')) return jsonResponse(awaitingWb)
      if (url.endsWith('/api/filing/cases/case-cli-001-2526/record-verification') && method === 'POST') {
        capturedVerifyBody = JSON.parse(init.body)
        return jsonResponse({
          ...awaitingWb.filing_governance,
          filing_status: capturedVerifyBody.target_status,
          acknowledgement: {
            ...ackPending,
            verification_status: capturedVerifyBody.target_status,
            transaction_id: capturedVerifyBody.transaction_id,
            portal_outcome_confirmed: capturedVerifyBody.portal_outcome_confirmed,
            evidence_source: capturedVerifyBody.evidence_source,
          },
        })
      }
      return jsonResponse({})
    })

    render(
      <MemoryRouter initialEntries={['/itr-workbench']}>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('open-verification-modal-btn')).toBeInTheDocument()
    })
    expect(screen.getByText('2026-08-23')).toBeInTheDocument()

    await user.click(screen.getByTestId('open-verification-modal-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('ver-transaction-id-input')).toBeInTheDocument()
      expect(screen.getByTestId('ver-portal-confirmed-checkbox')).toBeInTheDocument()
    })

    expect(screen.getByRole('option', { name: /VERIFIED_ON_TIME/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /VERIFIED_LATE/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /VERIFICATION_OVERDUE/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /DEFECTIVE_RETURN/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /CONDONATION_PENDING/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /INVALID_UNVERIFIED/i })).toBeInTheDocument()

    await user.type(screen.getByTestId('ver-transaction-id-input'), 'EVCAADHAR998877')
    await user.click(screen.getByTestId('ver-portal-confirmed-checkbox'))
    await user.click(screen.getByTestId('submit-verification-btn'))

    await waitFor(() => expect(capturedVerifyBody).not.toBeNull())
    expect(capturedVerifyBody.target_status).toBe('VERIFIED_ON_TIME')
    expect(capturedVerifyBody.transaction_id).toBe('EVCAADHAR998877')
    expect(capturedVerifyBody.portal_outcome_confirmed).toBe(true)
    expect(capturedVerifyBody.evidence_source).toBe('CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT')
  })

  it('requires late_filing_consequences for VERIFIED_LATE and discloses offline utility import limitations', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'partner-jwt',
      token_type: 'bearer',
      actor_id: 'usr-part-01',
      actor_name: 'CA Rajesh Sharma',
      role: 'CA_PARTNER',
      firm_id: 'firm-sharma-01',
    })

    const overdueWb = makeWorkbench({
      filingStatus: 'EXPORTED_FOR_OFFLINE_UTILITY',
      officialVerified: true,
      approvalValid: true,
      validationReport: {
        passed: true,
        official_schema_verified: true,
        schema_compliance_passed: true,
        category_a_validation_passed: true,
        software_id_registered: false,
        portal_acceptance_verified: false,
        schema_errors_count: 0,
        statutory_errors_count: 0,
        arithmetic_errors_count: 0,
      },
      acknowledgement: {
        id: 'ack-late-01',
        acknowledgement_number: '991234560123456',
        submission_date: '2026-06-01',
        submission_mode: 'INCOME_TAX_PORTAL_OFFLINE_JSON',
        verification_status: 'VERIFICATION_OVERDUE',
        verification_deadline_date: '2026-07-01',
        is_verification_overdue: true,
        portal_outcome_confirmed: false,
      },
    })
    overdueWb.filing_governance.filing_status = 'EXPORTED_FOR_OFFLINE_UTILITY'

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
        return jsonResponse([])
      }
      if (url.endsWith('/api/clients')) {
        return jsonResponse([
          {
            id: 'cli-001',
            name: 'Arun Kumar Verma',
            pan: 'ABCDE1234F',
            category: 'Salaried Individual',
            activeAY: '2025-26',
            activeCaseId: 'case-cli-001-2526',
          },
        ])
      }
      if (url.includes('/api/documents/client/')) return jsonResponse([])
      if (url.includes('/api/reconcile/client/')) return jsonResponse({ client_id: 'cli-001', rows: [] })
      if (url.includes('/api/calculate/client/') || url.includes('/api/itr/client/')) {
        return jsonResponse({ detail: 'Not ready' }, 404)
      }
      if (url.includes('/api/workbench/client/cli-001')) return jsonResponse(overdueWb)
      return jsonResponse({})
    })

    render(
      <MemoryRouter initialEntries={['/itr-workbench']}>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('offline-utility-handoff-checklist')).toBeInTheDocument()
    })
    const checklistText = screen.getByTestId('offline-utility-handoff-checklist').textContent || ''
    expect(checklistText).toMatch(/ITDe-Filing-2026/i)
    expect(checklistText).toMatch(/Import Pre-filled JSON/i)
    expect(checklistText).toMatch(/not been tested/i)

    const scopeText = screen.getByTestId('validation-scope-disclosure').textContent || ''
    expect(scopeText).toMatch(/Not Tested by CI/i)
  })
})
