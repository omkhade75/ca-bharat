import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { AppProvider } from '../../../../context/AppContext'
import ClientPortalDashboard from '../ClientPortalDashboard'
import TaxReconciliationModule from '../../tax-reconciliation/TaxReconciliationModule'
import ITRWorkbenchPanel from '../../tax-reconciliation/ITRWorkbenchPanel'
import FirmClientsModule from '../../firm-clients/FirmClientsModule'
import { apiClient } from '../../../../services/apiClient'

vi.mock('canvas-confetti', () => ({ default: vi.fn() }))

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('Phase 4: Client Journey (Kirana/Salaried), Mismatch Clarify, Offline Handoff & Ops Queue', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()
  })

  it('completes Client Portal extended profile, Kirana Sec 44AD questionnaire, checklist, and verified download', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'client-tok-phase4',
      token_type: 'bearer',
      actor_id: 'usr-kirana',
      actor_name: 'Ramesh Kirana Store',
      role: 'CLIENT',
      firm_id: 'firm-p4',
      linked_client_id: 'cli-kirana',
    })

    let savedProfile = null
    let savedQuestionnaire = null
    let downloadedDoc = false

    const baseSummary = {
      case_id: 'case-kirana-4',
      firm_name: 'Sharma & Co. Chartered Accountants',
      client_id: 'cli-kirana',
      client_name: 'Ramesh Kirana Store',
      pan: 'ABCPK7711M',
      assessment_year: '2025-26',
      period_type: 'ANNUAL',
      statutory_version_id: 'AY_2025_26',
      workflow_status: 'DOCUMENTS_PENDING',
      client_status_label: 'Waiting for Your Documents',
      consent_status: 'ACTIVE',
      personal_info: {
        email: 'ramesh@kirana.in',
        mobile: '9822011223',
        dob_or_doi: '1984-03-21',
        father_name: '',
        address_line: '',
        city: '',
        state_code: '27',
        pin_code: '',
      },
      bank_details: {
        bank_name: 'SBI',
        ifsc_code: 'SBIN0000300',
        account_number: '30011223344',
        account_type: 'SB',
      },
      occupation_profile: 'SALARIED',
      tax_questionnaire: {},
      document_checklist: [
        {
          category: 'BUSINESS_RECORD',
          title: 'Annual Sales Tally / Daybook Summary',
          description: 'Summary of total yearly shop sales (UPI/bank + cash).',
          required: true,
          status: 'UPLOADED',
          matching_doc_ids: ['doc-k1'],
        },
      ],
      documents: [
        {
          id: 'doc-k1',
          filename: 'Kirana_Sales.pdf',
          category: 'BUSINESS_RECORD',
          page_count: 2,
          processing_status: 'PARSED',
          verification_badge: 'Submitted',
          uploaded_at: '2026-07-01T10:00:00Z',
        },
      ],
      pending_actions: [],
      clarifications: [],
      missing_prompts: [],
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()
      if (url.endsWith('/api/portal/me')) {
        return jsonResponse({
          actor_name: 'Ramesh Kirana Store',
          client_id: 'cli-kirana',
          name: 'Ramesh Kirana Store',
          pan: 'ABCPK7711M',
          firm_name: 'Sharma & Co. Chartered Accountants',
          cases: [{ case_id: 'case-kirana-4', assessment_year: '2025-26', selected_itr_form: 'ITR-4 (Sugam)' }],
        })
      }
      if (url.endsWith('/api/portal/cases/case-kirana-4/profile') && method === 'PUT') {
        savedProfile = JSON.parse(init.body)
        return jsonResponse({ status: 'UPDATED' })
      }
      if (url.endsWith('/api/portal/cases/case-kirana-4/questionnaire') && method === 'PUT') {
        savedQuestionnaire = JSON.parse(init.body)
        return jsonResponse({
          ...baseSummary,
          occupation_profile: 'SHOPKEEPER_RETAIL',
          tax_questionnaire: savedQuestionnaire,
          tax_summary: {
            recommended_itr_form: 'ITR-4 (Sugam)',
            recommended_regime: 'NEW_REGIME_115BAC',
            gross_total_income: 286000,
            new_regime_tax: 0,
            old_regime_tax: 0,
            tds_credits: 0,
            refund_due: 0,
            balance_payable: 0,
            filing_ready: false,
          },
        })
      }
      if (url.endsWith('/api/portal/cases/case-kirana-4/documents/doc-k1/download')) {
        downloadedDoc = true
        return new Response(new Blob(['%PDF-1.4\n%test']), {
          status: 200,
          headers: {
            'Content-Type': 'application/pdf',
            'Content-Disposition': 'attachment; filename="Kirana_Sales.pdf"',
          },
        })
      }
      if (url.endsWith('/api/portal/cases/case-kirana-4')) {
        return jsonResponse(baseSummary)
      }
      return jsonResponse({ detail: `Unhandled ${method} ${url}` }, 404)
    })

    // Ensure URL createObjectURL / revokeObjectURL exist in jsdom
    globalThis.URL.createObjectURL = vi.fn(() => 'blob:mock-url')
    globalThis.URL.revokeObjectURL = vi.fn()

    render(
      <MemoryRouter initialEntries={['/portal/case-kirana-4']}>
        <AppProvider>
          <Routes>
            <Route path="/portal/:caseId" element={<ClientPortalDashboard />} />
          </Routes>
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('portal-father-name-input')).toBeInTheDocument()
    })

    await user.type(screen.getByTestId('portal-father-name-input'), 'Hariram Agarwal')
    await user.type(screen.getByTestId('portal-address-line-input'), 'Shop 12 MG Bazaar')
    await user.type(screen.getByTestId('portal-city-input'), 'Pune')
    await user.type(screen.getByTestId('portal-pin-code-input'), '411001')
    await user.click(screen.getByTestId('portal-save-profile-btn'))

    await waitFor(() => {
      expect(savedProfile?.father_name).toBe('Hariram Agarwal')
      expect(savedProfile?.pin_code).toBe('411001')
    })

    // Switch to Kirana Shopkeeper (Sec 44AD) & submit digital + cash turnover
    await user.selectOptions(screen.getByTestId('portal-occupation-select'), 'SHOPKEEPER_RETAIL')
    await user.type(screen.getByTestId('portal-q-digital-receipts'), '2500000')
    await user.type(screen.getByTestId('portal-q-cash-receipts'), '1700000')
    await user.click(screen.getByTestId('portal-save-questionnaire-btn'))

    await waitFor(() => {
      expect(savedQuestionnaire?.occupation_profile).toBe('SHOPKEEPER_RETAIL')
      expect(savedQuestionnaire?.digital_upi_receipts).toBe(2500000)
      expect(screen.getByText(/Prepared under ITR-4 \(Sugam\)/i)).toBeInTheDocument()
    })

    expect(screen.getByTestId('portal-document-checklist')).toHaveTextContent('Annual Sales Tally / Daybook Summary')
    await user.click(screen.getByTestId('portal-download-doc-doc-k1'))
    await waitFor(() => expect(downloadedDoc).toBe(true))
  })

  it('displays plain-English mismatch explanation + Ask Client to Clarify, Offline Handoff Checklist, and Firm Operations Queue', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'partner-tok-p4',
      token_type: 'bearer',
      actor_id: 'staff-partner-01',
      actor_name: 'CA Rajesh Sharma',
      role: 'CA_PARTNER',
      firm_id: 'firm-sharma-01',
    })

    let rowClarifyCalled = false
    let integrityChecked = false

    const seededClient = {
      id: 'client-p4-1',
      pan: 'ABCPS9911K',
      name: 'Siddharth Salaried',
      category: 'Individual - Salaried',
      occupation_profile: 'SALARIED',
      assessment_year: '2025-26',
    }
    const seededDocs = [
      {
        id: 'doc-p4-f16',
        client_id: 'client-p4-1',
        client_pan: 'ABCPS9911K',
        case_id: 'case-p4-1',
        assessment_year: 'AY 2025-26',
        filename: 'Form16.pdf',
        category: 'FORM_16',
        processing_status: 'PARSED',
        ca_review_status: 'VERIFIED',
        extraction_supported: true,
        extracted_data: { part_b: { gross_salary: 1650000 }, part_a: { total_tax_deposited: 145000 } },
        citations: [],
        corrected_fields: {},
      },
      {
        id: 'doc-p4-26as',
        client_id: 'client-p4-1',
        client_pan: 'ABCPS9911K',
        case_id: 'case-p4-1',
        assessment_year: 'AY 2025-26',
        filename: 'Form26AS.pdf',
        category: 'FORM_26AS',
        processing_status: 'PARSED',
        ca_review_status: 'VERIFIED',
        extraction_supported: true,
        extracted_data: { total_tds_credit_claimed: 138000 },
        citations: [],
        corrected_fields: {},
      },
      {
        id: 'doc-p4-ais',
        client_id: 'client-p4-1',
        client_pan: 'ABCPS9911K',
        case_id: 'case-p4-1',
        assessment_year: 'AY 2025-26',
        filename: 'AIS.pdf',
        category: 'AIS',
        processing_status: 'PARSED',
        ca_review_status: 'VERIFIED',
        extraction_supported: true,
        extracted_data: { items: [] },
        citations: [],
        corrected_fields: {},
      },
    ]

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()

      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/firm/users')) return jsonResponse([])
      if (url.endsWith('/api/firm/cases')) {
        return jsonResponse([{ id: 'case-p4-1', case_id: 'case-p4-1', client_id: 'client-p4-1', assessment_year: '2025-26' }])
      }
      if (url.endsWith('/api/clients')) return jsonResponse([seededClient])
      if (url.endsWith('/api/audit/logs')) return jsonResponse([])
      if (url.includes('/api/documents/client/')) return jsonResponse(seededDocs)
      if (url.includes('/api/calculate/client/')) return jsonResponse({ detail: 'Not computed' }, 404)
      if (url.includes('/api/itr/client/')) return jsonResponse({ detail: 'Not selected' }, 404)
      if (url.includes('/api/filing/client/')) return jsonResponse({ detail: 'Not ready' }, 404)
      if (url.includes('/api/reconcile/client/client-p4-1/rows/row-tds-192/clarify') && method === 'POST') {
        rowClarifyCalled = true
        return jsonResponse({
          id: 'clr-99',
          field_path: 'taxes_paid.tds_salary_192',
          question_title: 'Confirm: Salary TDS Credit u/s 192',
          question_prompt: 'Please check TDS difference.',
          status: 'OPEN',
        })
      }
      if (url.includes('/api/reconcile/client/')) {
        return jsonResponse({
          client_id: 'client-p4-1',
          case_id: 'case-p4-1',
          client_pan: 'ABCPS9911K',
          client_name: 'Siddharth Salaried',
          assessment_year: '2025-26',
          total_items: 1,
          total_discrepancies: 1,
          high_risk_count: 1,
          all_reconciled: false,
          rows: [
            {
              id: 'row-tds-192',
              category: 'Tax Deducted at Source',
              field_label: 'Salary TDS Credit u/s 192',
              form_16_value: 145000,
              form_26as_value: 138000,
              ais_value: 138000,
              variance: 7000,
              match_status: 'MISMATCH_VARIANCE',
              notice_risk: 'HIGH',
              statutory_rule: 'Rule 37BA & Sec 143(1)(a)',
              explanation: 'Salary TDS mismatch of Rs 7,000.',
              simple_explanation: 'Tax deducted on Form 16 differs from TRACES Form 26AS by ₹7,000.00.',
              suggested_clarification_prompt: 'Please check with your employer payroll team.',
              suggested_field_path: 'taxes_paid.tds_salary_192',
              recommended_action: 'CLAIM_PORTAL_SAFE',
              is_resolved: false,
              resolved_value: 138000,
            },
          ],
        })
      }
      if (url.endsWith('/api/firm/operations/queue')) {
        return jsonResponse({
          firm_id: 'firm-sharma-01',
          summary: {
            total_cases: 1,
            awaiting_consent: 0,
            awaiting_documents: 0,
            open_clarifications: 1,
            answered_clarifications: 0,
            awaiting_partner_review: 0,
            verified_filed: 0,
          },
          items: [
            {
              case_id: 'case-p4-1',
              client_id: 'client-p4-1',
              client_name: 'Siddharth Salaried',
              client_pan: 'ABCPS9911K',
              occupation_profile: 'SALARIED',
              selected_itr_form: 'ITR-1 (Sahaj)',
              filing_status: 'VALIDATION_FAILED',
              documents_total: 2,
              documents_verified: 2,
              open_clarifications: 1,
              answered_clarifications: 0,
              next_action_label: 'Waiting on taxpayer reply for 1 clarification request(s)',
            },
          ],
        })
      }
      if (url.endsWith('/api/storage/health')) {
        return jsonResponse({
          documents_total: 2,
          encryption_at_rest_configured: true,
          backup_encryption_configured: true,
          default_retention_years: 6,
          documents_under_legal_hold: 0,
        })
      }
      if (url.endsWith('/api/storage/verify-integrity')) {
        integrityChecked = true
        return jsonResponse({ status: 'HEALTHY', verified_ok: 2, failure_count: 0 })
      }
      return jsonResponse({ detail: `Unhandled ${method} ${url}` }, 404)
    })

    // Part 1: TaxReconciliationModule mismatch clarification button
    const { unmount } = render(
      <MemoryRouter>
        <AppProvider>
          <TaxReconciliationModule />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Tax deducted on Form 16 differs from TRACES Form 26AS/i)).toBeInTheDocument()
    })

    await user.click(screen.getByTestId('recon-ask-client-row-tds-192'))
    await waitFor(() => expect(rowClarifyCalled).toBe(true))
    unmount()

    // Part 2: Offline Utility Handoff Checklist inside ITRWorkbenchPanel when EXPORTED_FOR_OFFLINE_UTILITY
    const mockWb = {
      case_id: 'case-p4-1',
      client_id: 'client-p4-1',
      client_pan: 'ABCPS9911K',
      client_name: 'Siddharth Salaried',
      selected_itr_form: 'ITR-1 (Sahaj)',
      tax_year: '2025-26',
      statutory_version_id: 'AY_2025_26',
      snapshot_version: 2,
      snapshot_hash: 'abc12345',
      schedules: [],
      missing_field_prompts: [],
      clarifications: [],
      validation_errors: [],
      recent_audits: [],
      filing_governance: {
        filing_status: 'EXPORTED_FOR_OFFLINE_UTILITY',
        official_schema_verified: true,
        package_checksum: 'sha256-test',
        snapshot_version: 2,
        eri_submission_enabled: false,
        lifecycle_events: [],
        validation_report: { passed: true, schema_errors_count: 0, issues: [] },
      },
    }
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.includes('/api/workbench/')) return jsonResponse(mockWb)
      if (url.endsWith('/api/filing/cases/case-p4-1/lifecycle')) return jsonResponse(mockWb.filing_governance)
      if (url.endsWith('/api/filing/schemas')) return jsonResponse({ schemas: [] })
      if (url.endsWith('/api/itr/forms')) return jsonResponse([])
      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01' })
      if (url.endsWith('/api/clients')) return jsonResponse([seededClient])
      if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
        return jsonResponse([])
      }
      if (url.endsWith('/api/firm/operations/queue')) {
        return jsonResponse({
          firm_id: 'firm-sharma-01',
          summary: { total_cases: 1, awaiting_consent: 0, awaiting_documents: 0, open_clarifications: 1, answered_clarifications: 0, awaiting_partner_review: 0, verified_filed: 0 },
          items: [{ case_id: 'case-p4-1', client_id: 'client-p4-1', client_name: 'Siddharth Salaried', client_pan: 'ABCPS9911K', occupation_profile: 'SALARIED', selected_itr_form: 'ITR-1 (Sahaj)', filing_status: 'EXPORTED_FOR_OFFLINE_UTILITY', documents_total: 2, documents_verified: 2, open_clarifications: 1, answered_clarifications: 0, next_action_label: 'Upload JSON on incometax.gov.in' }],
        })
      }
      if (url.endsWith('/api/storage/health')) {
        return jsonResponse({
          documents_total: 2,
          encryption_at_rest_configured: true,
          backup_encryption_configured: true,
          default_retention_years: 6,
          documents_under_legal_hold: 0,
        })
      }
      if (url.endsWith('/api/storage/verify-integrity')) {
        integrityChecked = true
        return jsonResponse({ status: 'HEALTHY', verified_ok: 2, failure_count: 0 })
      }
      return jsonResponse({})
    })

    const wbRender = render(
      <MemoryRouter>
        <AppProvider>
          <ITRWorkbenchPanel client={seededClient} caseId="case-p4-1" isPartner={true} />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('offline-utility-handoff-checklist')).toBeInTheDocument()
      expect(screen.getByText(/Direct Type-2 ERI Disabled/i)).toBeInTheDocument()
    })
    wbRender.unmount()

    // Part 3: Firm Operations Queue & Storage Integrity Verification
    render(
      <MemoryRouter>
        <AppProvider>
          <FirmClientsModule />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByTestId('tab-operations-queue')).toBeInTheDocument())
    await user.click(screen.getByTestId('tab-operations-queue'))

    await waitFor(() => {
      expect(screen.getByTestId('operations-queue-panel')).toBeInTheDocument()
      expect(screen.getByTestId('storage-backup-card')).toBeInTheDocument()
      expect(screen.getByText(/Configurable Retention & Recovery/i)).toBeInTheDocument()
      expect(screen.getByText(/Independent Key/i)).toBeInTheDocument()
      expect(screen.getByText(/Internal Default: 6 yrs by category\/AY/i)).toBeInTheDocument()
    })

    await user.click(screen.getByTestId('btn-verify-storage-integrity'))
    await waitFor(() => expect(integrityChecked).toBe(true))
  })
})
