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

function buildMockWorkbench({
  salaryValue = 1200000,
  correctedSalary = null,
  salaryStatus = 'AUTO_POPULATED',
  salaryReason = null,
  netRefund = 15000,
  snapshotVersion = 1,
  clarifications = [],
  audits = [],
} = {}) {
  return {
    canonical_case_id: 'canon-001',
    firm_id: 'firm-sharma-01',
    client_id: 'cli-001',
    case_id: 'case-cli-001-2526',
    client_pan: 'ABCDE1234F',
    client_name: 'Arun Kumar Verma',
    assessment_year: '2025-26',
    period_type: 'AY',
    statutory_version_id: 'FINANCE_ACT_2024_AY_2025_26',
    selected_itr_form: 'ITR-1 (Sahaj)',
    recommended_itr_form: 'ITR-1 (Sahaj)',
    recommended_regime: 'NEW_REGIME_115BAC',
    official_schema_version: 'CBDT-ITR1-AY2025-26-v1',
    official_xsd_verified: false,
    schema_validation_note: 'Internal canonical mapping only; not yet validated against official CBDT XSD schema.',
    snapshot_version: snapshotVersion,
    snapshot_hash: `hashv${snapshotVersion}abcdef123456`,
    ca_review_status: 'PENDING_REVIEW',
    is_ca_approved: false,
    ca_approver: null,
    completeness_pct: 75.0,
    total_fields: 4,
    populated_fields: 3,
    missing_fields_count: 1,
    requires_review_count: 0,
    validation_errors: [],
    schedules: [
      {
        schedule_id: 'Schedule_S',
        title: 'Schedule S — Income from Salary',
        statutory_section: 'Sec 15-17',
        populated_count: 1,
        missing_count: 0,
        review_count: 0,
        corrected_count: correctedSalary !== null ? 1 : 0,
        fields: [
          {
            field_path: 'salary.gross_salary',
            section_key: 'income_salary',
            field_label: 'Gross Salary u/s 17(1)',
            schedule_id: 'Schedule_S',
            official_field_id: 'SchS.Salary17_1',
            value_type: 'currency',
            original_value: 1200000,
            corrected_value: correctedSalary,
            effective_value: correctedSalary !== null ? correctedSalary : salaryValue,
            field_status: salaryStatus,
            requirement: 'MANDATORY',
            validation_rule: 'non_negative_number',
            validation_error: null,
            source_document_id: 'doc-f16-1',
            source_document_name: 'form16_arun.pdf',
            source_page_number: 2,
            source_citation: { excerpt: 'Salary u/s 17(1): 12,00,000' },
            corrected_by: correctedSalary !== null ? 'CA Rajesh Sharma' : null,
            correction_reason: salaryReason,
            client_question_prompt: 'Confirm gross salary matches all employers.',
          },
        ],
      },
      {
        schedule_id: 'Schedule_OS',
        title: 'Schedule OS — Income from Other Sources',
        statutory_section: 'Sec 56',
        populated_count: 0,
        missing_count: 1,
        review_count: 0,
        corrected_count: 0,
        fields: [
          {
            field_path: 'other_sources.savings_interest',
            section_key: 'income_other_sources',
            field_label: 'Savings Bank Interest',
            schedule_id: 'Schedule_OS',
            official_field_id: 'SchOS.SavInt',
            value_type: 'currency',
            original_value: null,
            corrected_value: null,
            effective_value: null,
            field_status: 'MISSING',
            requirement: 'CONDITIONAL',
            validation_rule: 'non_negative_number',
            source_document_name: null,
            source_page_number: null,
            client_question_prompt: 'Please share savings interest earned across all bank accounts.',
          },
        ],
      },
    ],
    missing_field_prompts: [
      {
        field_path: 'other_sources.savings_interest',
        field_label: 'Savings Bank Interest',
        schedule_id: 'Schedule_OS',
        prompt: 'Please share savings interest earned across all bank accounts.',
      },
    ],
    clarifications,
    computation_summary: {
      salary_net: (correctedSalary !== null ? correctedSalary : salaryValue) - 75000,
      house_property_net: 0,
      business_net: 0,
      capital_gains_total: 0,
      other_sources_total: 0,
      gross_total_income: (correctedSalary !== null ? correctedSalary : salaryValue) - 75000,
      chapter_vi_a_total: 0,
      total_taxes_paid: 95000,
      old_regime: { total_tax_liability: 135000, refund_amount: 0, tax_due_amount: 40000 },
      new_regime: {
        total_tax_liability: correctedSalary !== null ? 98000 : 80000,
        refund_amount: netRefund,
        tax_due_amount: correctedSalary !== null ? 3000 : 0,
      },
    },
    canonical_payload: {},
    recent_field_audits: audits,
  }
}

describe('Phase 2: Canonical ITR Preparation Workbench & Client Portal', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()
  })

  it('renders schedule-by-schedule ITR Workbench, applies CA field correction with mandatory reason, and recalculates', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'ca-partner-jwt',
      token_type: 'bearer',
      actor_id: 'usr-partner-01',
      actor_name: 'CA Rajesh Sharma',
      role: 'CA_PARTNER',
      firm_id: 'firm-sharma-01',
    })

    let currentWb = buildMockWorkbench({
      clarifications: [
        {
          id: 'clr-ans-1',
          field_path: 'other_sources.savings_interest',
          question_title: 'Confirm Savings Interest',
          question_prompt: 'Please share savings interest from SBI passbook.',
          status: 'CLIENT_ANSWERED',
          requested_by: 'CA Rajesh Sharma',
          requested_at: '2026-06-15T10:00:00Z',
          client_response_text: 'Confirmed per SBI passbook',
          client_submitted_value: 14500,
          ca_internal_notes: 'Check AIS match before sign-off',
        },
      ],
    })
    let patchPayload = null
    let acceptedClarId = null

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
      if (url.endsWith('/api/workbench/cases/case-cli-001-2526/fields') && method === 'PATCH') {
        patchPayload = JSON.parse(init?.body || '{}')
        currentWb = buildMockWorkbench({
          correctedSalary: Number(patchPayload.value),
          salaryStatus: 'CA_CORRECTED',
          salaryReason: patchPayload.reason,
          netRefund: 0,
          snapshotVersion: 2,
          clarifications: currentWb.clarifications,
        })
        return jsonResponse(currentWb)
      }
      if (url.endsWith('/api/workbench/cases/case-cli-001-2526/clarifications/clr-ans-1/accept') && method === 'POST') {
        acceptedClarId = 'clr-ans-1'
        currentWb = buildMockWorkbench({
          correctedSalary: 1320000,
          salaryStatus: 'CA_CORRECTED',
          salaryReason: 'Revised Form 16 bonus',
          netRefund: 0,
          snapshotVersion: 3,
          clarifications: [
            {
              ...currentWb.clarifications[0],
              status: 'CA_ACCEPTED',
            },
          ],
        })
        return jsonResponse(currentWb)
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
      expect(screen.getByTestId('itr-workbench-panel')).toBeInTheDocument()
    })

    expect(screen.getByText(/form16_arun\.pdf \(Pg 2\)/i)).toBeInTheDocument()
    expect(screen.getByTestId('official-schema-badge')).toHaveTextContent(/Draft ITR Preview/i)
    expect(screen.getByTestId('schedule-tab-Schedule_S')).toBeInTheDocument()
    expect(screen.getByTestId('schedule-tab-Schedule_OS')).toBeInTheDocument()

    // Open Correct modal for Gross Salary and submit with mandatory reason
    await user.click(screen.getByTestId('correct-field-salary.gross_salary'))
    const valueInput = screen.getByLabelText(/Corrected Value/i)
    await user.clear(valueInput)
    await user.type(valueInput, '1320000')
    await user.type(screen.getByLabelText(/Mandatory Audit Reason/i), 'Revised Form 16 bonus included')
    await user.click(screen.getByTestId('submit-correction-btn'))

    await waitFor(() => {
      expect(patchPayload).toEqual({
        field_path: 'salary.gross_salary',
        action: 'CORRECT',
        value: 1320000,
        reason: 'Revised Form 16 bonus included',
      })
    })

    expect(screen.getByText(/CA-corrected/i)).toBeInTheDocument()
    expect(screen.getByText(/Original Extracted:/i)).toBeInTheDocument()

    // Accept answered clarification into canonical snapshot
    await user.click(screen.getByTestId('accept-clarification-clr-ans-1'))
    await waitFor(() => {
      expect(acceptedClarId).toBe('clr-ans-1')
    })
    expect(screen.getByText('CA_ACCEPTED')).toBeInTheDocument()
  })

  it('lets authenticated CLIENT answer clarifications, confirm income fields, and upload supporting documents without exposing CA controls', async () => {
    const user = userEvent.setup()
    apiClient.setSession({
      access_token: 'client-jwt',
      token_type: 'bearer',
      actor_id: 'usr-client-01',
      actor_name: 'Arun Kumar Verma',
      role: 'CLIENT',
      firm_id: 'firm-sharma-01',
      linked_client_id: 'cli-001',
    })

    let clarReplyPayload = null
    let incomeConfirmPayload = null
    let uploadedCategory = null

    const portalCase = {
      case_id: 'case-cli-001-2526',
      assessment_year: '2025-26',
      client_name: 'Arun Kumar Verma',
      pan: 'ABCDE1234F',
      firm_name: 'Sharma & Co. Chartered Accountants',
      client_status_label: 'In Review',
      consent_status: 'ACTIVE',
      pending_actions: ['Clarification Requested: Confirm SBI Savings Interest'],
      personal_info: { email: 'arun@demo.in', mobile: '9820011223', dob_or_doi: '1990-05-12' },
      bank_details: { bank_name: 'HDFC Bank', ifsc_code: 'HDFC0000060', account_number: '1234567890' },
      documents: [],
      clarifications: [
        {
          id: 'clr-open-1',
          field_path: 'other_sources.savings_interest',
          question_title: 'Confirm SBI Savings Interest',
          question_prompt: 'Enter total savings interest earned from SBI & HDFC accounts.',
          status: 'OPEN',
          requested_at: '2026-06-15T10:00:00Z',
        },
      ],
      tax_summary: {
        recommended_itr_form: 'ITR-1',
        recommended_regime: 'NEW_REGIME_115BAC',
        filing_ready: false,
        gross_total_income: 1200000,
        tds_credits: 95000,
        new_regime_tax: 80000,
        old_regime_tax: 120000,
        refund_due: 15000,
        balance_payable: 0,
      },
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()

      if (url.endsWith('/api/firm')) return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co.' })
      if (url.endsWith('/api/portal/me')) {
        return jsonResponse({
          client_id: 'cli-001',
          name: 'Arun Kumar Verma',
          cases: [{ case_id: 'case-cli-001-2526', assessment_year: '2025-26', selected_itr_form: 'ITR-1' }],
        })
      }
      if (url.endsWith('/api/portal/cases/case-cli-001-2526/clarifications/clr-open-1') && method === 'PUT') {
        clarReplyPayload = JSON.parse(init?.body || '{}')
        portalCase.clarifications[0] = {
          ...portalCase.clarifications[0],
          status: 'CLIENT_ANSWERED',
          client_response_text: clarReplyPayload.response_text,
          client_submitted_value: clarReplyPayload.submitted_value,
        }
        return jsonResponse(portalCase.clarifications[0])
      }
      if (url.endsWith('/api/portal/cases/case-cli-001-2526/income-confirm') && method === 'PUT') {
        incomeConfirmPayload = JSON.parse(init?.body || '{}')
        return jsonResponse({ status: 'CONFIRMED', updated_fields: Object.keys(incomeConfirmPayload.updates || {}) })
      }
      if (url.endsWith('/api/portal/cases/case-cli-001-2526/documents') && method === 'POST') {
        uploadedCategory = init?.body?.get ? init.body.get('category') : 'BANK_STATEMENT'
        const newDoc = {
          id: 'doc-p-1',
          filename: 'sbi_interest_cert.pdf',
          category: uploadedCategory || 'BANK_STATEMENT',
          page_count: 1,
          processing_status: 'PARSED',
          verification_badge: 'Submitted',
        }
        portalCase.documents = [newDoc]
        return jsonResponse(newDoc)
      }
      if (url.endsWith('/api/portal/cases/case-cli-001-2526') && method === 'GET') {
        return jsonResponse(portalCase)
      }
      return jsonResponse({ detail: `Unhandled ${method} ${url}` }, 404)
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
      expect(screen.getByTestId('portal-clarifications-card')).toBeInTheDocument()
    })

    const clarBlock = within(screen.getByTestId('portal-clarification-clr-open-1'))
    await user.type(clarBlock.getByPlaceholderText(/Type your response/i), 'Credited across two SBI accounts')
    await user.type(clarBlock.getByPlaceholderText(/e.g. 15000/i), '11200')
    await user.click(screen.getByTestId('portal-submit-clarification-clr-open-1'))

    await waitFor(() => {
      expect(clarReplyPayload).toEqual({
        response_text: 'Credited across two SBI accounts',
        submitted_value: 11200,
      })
    })

    // Confirm additional income
    const incomeSection = within(screen.getByTestId('portal-income-confirm-card'))
    await user.type(incomeSection.getByPlaceholderText(/e.g. 12500/i), '11200')
    await user.click(screen.getByTestId('portal-confirm-income-btn'))

    await waitFor(() => {
      expect(incomeConfirmPayload?.updates?.['other_sources.savings_interest']).toBe(11200)
    })

    // Upload supporting PDF
    const uploadFormEl = screen.getByTestId('portal-upload-form')
    const fileInput = uploadFormEl.querySelector('input[type="file"]')
    const fakePdf = new File(['%PDF-1.4 test'], 'sbi_interest_cert.pdf', { type: 'application/pdf' })
    await user.upload(fileInput, fakePdf)
    await user.click(screen.getByTestId('portal-upload-submit-btn'))

    await waitFor(() => {
      expect(uploadedCategory).toBe('BANK_STATEMENT')
    })

    // Strictly verify CA internal controls & internal notes remain absent
    expect(screen.queryByText(/Internal CA Note/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Accept into Canonical ITR/i)).not.toBeInTheDocument()
  })
})
