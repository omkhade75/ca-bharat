import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppProvider, useApp } from '../../../../context/AppContext'
import FirmClientsModule from '../../firm-clients/FirmClientsModule'
import GuidedDemoDrawer from '../../../common/GuidedDemoDrawer'
import DocumentIntelligenceModule from '../../document-intelligence/DocumentIntelligenceModule'
import TaxReconciliationModule from '../TaxReconciliationModule'
import InsightsDeliveryModule from '../../insights-delivery/InsightsDeliveryModule'
import { apiClient } from '../../../../services/apiClient'

vi.mock('canvas-confetti', () => ({ default: vi.fn() }))

function jsonRes(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const DEMO_CLIENTS = [
  {
    id: 'demo-firm-01_salary',
    pan: 'DEMO-01',
    name: 'Rahul Sharma',
    legal_type: 'INDIVIDUAL',
    occupation_profile: 'SALARIED',
    category: 'Individual - Salaried',
    tier: 'Demo',
    recommended_itr: 'ITR-1',
    assessment_year: '2026-27',
    active_case_id: 'case-demo-01',
    is_synthetic_demo: true,
    synthetic_case_key: '01_salary',
    consent_status: 'ACTIVE',
  },
  {
    id: 'demo-firm-02_shopkeeper',
    pan: 'DEMO-02',
    name: 'Ramesh Kirana Store',
    legal_type: 'INDIVIDUAL',
    occupation_profile: 'SHOPKEEPER_RETAIL',
    category: 'Individual - Proprietorship / Multi-Income (Actual Profit)',
    tier: 'Demo',
    recommended_itr: 'ITR-3',
    assessment_year: '2026-27',
    active_case_id: 'case-demo-02',
    is_synthetic_demo: true,
    synthetic_case_key: '02_shopkeeper',
    consent_status: 'ACTIVE',
  },
  {
    id: 'demo-firm-03_company',
    pan: 'DEMO-03',
    name: 'Apex Tech Solutions Pvt Ltd',
    legal_type: 'COMPANY',
    occupation_profile: null,
    category: 'Domestic Company (Private & Public Limited)',
    tier: 'Demo',
    recommended_itr: 'ITR-6',
    assessment_year: '2026-27',
    active_case_id: 'case-demo-03',
    is_synthetic_demo: true,
    synthetic_case_key: '03_company',
    consent_status: 'ACTIVE',
  },
  {
    id: 'demo-firm-04_student',
    pan: 'DEMO-04',
    name: 'Ananya Verma (Student Consultant)',
    legal_type: 'INDIVIDUAL',
    occupation_profile: 'STUDENT',
    category: 'Individual - Student & Freelance Consultant',
    tier: 'Demo',
    recommended_itr: 'ITR-3',
    assessment_year: '2026-27',
    active_case_id: 'case-demo-04',
    is_synthetic_demo: true,
    synthetic_case_key: '04_student',
    consent_status: 'ACTIVE',
  },
]

const DEMO_MANIFEST = {
  dataset_root: 'CA_Bharat_AI_Demo_Data',
  files: [
    { case: '01_salary', file: '01_salary/upload_first/form16_part_b.pdf', phase: 'initial' },
    { case: '01_salary', file: '01_salary/follow_up/corrected_form26as.pdf', phase: 'follow_up' },
    { case: '02_shopkeeper', file: '02_shopkeeper/upload_first/sales_register.csv', phase: 'initial' },
    {
      case: '02_shopkeeper',
      file: '02_shopkeeper/upload_first/sales_register.xlsx',
      phase: 'initial',
      duplicate_of: '02_shopkeeper/upload_first/sales_register.csv',
    },
    { case: '02_shopkeeper', file: '02_shopkeeper/follow_up/municipal_tax_receipt.pdf', phase: 'follow_up' },
    { case: '03_company', file: '03_company/upload_first/profit_loss.pdf', phase: 'initial' },
  ],
}

const CORP_TAX_CALC = {
  client_id: 'demo-firm-03_company',
  case_id: 'case-demo-03',
  client_pan: 'DEMO-03',
  client_name: 'Apex Tech Solutions Pvt Ltd',
  assessment_year: '2026-27',
  is_corporate_preview: true,
  tax_liability_note: 'ITR-6 Preview: Corporate tax liability (Sec 115BAA / MAT u/s 115JB) pending CA input.',
  recommended_regime: 'CORPORATE_PENDING_CA_INPUT',
  tax_savings: 0,
  selected_itr_form: 'ITR-6 (Corporate Preview — Official Statutory Unsupported)',
  data_source: 'VALIDATED_BACKEND_DOCUMENTS',
  validation_status: 'READY',
  validation_gate: { core_parsed_docs: 4, applied_corrections_count: 1, has_validated_data: true },
  income_summary: {
    income_salaries: 0,
    income_house_property: 0,
    income_pgbp: 1550000,
    total_capital_gains: 0,
    total_other_sources: 0,
    gross_total_income: 1550000,
  },
  business_financials: {
    gross_revenue: 8650000,
    total_expenses: 7100000,
    book_profit: 1550000,
  },
  balance_sheet_financials: {
    total_assets: 6150000,
    receivables: 2350000,
    total_liabilities_and_equity: 6150000,
  },
  taxes_paid: { tds_tcs_credit: 0, advance_tax: 0, total_taxes_paid: 0 },
  financial_validation: { findings: [] },
  ca_sign_off_status: 'PENDING_CA_REVIEW',
}

const CORP_WORKBENCH = {
  canonical_case_id: 'canon-corp-03',
  firm_id: 'firm-sharma-01',
  client_id: 'demo-firm-03_company',
  case_id: 'case-demo-03',
  client_pan: 'DEMO-03',
  client_name: 'Apex Tech Solutions Pvt Ltd',
  assessment_year: '2026-27',
  period_type: 'AY',
  statutory_version_id: 'FINANCE_ACT_2025_AY_2026_27',
  selected_itr_form: 'ITR-6 (Corporate Preview — Official Statutory Unsupported)',
  recommended_itr_form: 'ITR-6 (Corporate Preview)',
  recommended_regime: 'CORPORATE_PENDING_CA_INPUT',
  official_schema_version: 'CBDT-ITR6-PREVIEW-ONLY',
  official_xsd_verified: false,
  official_schema_verified: false,
  schema_validation_note: 'ITR-6 is in Corporate Preview mode; official statutory schema JSON export is disabled.',
  snapshot_version: 2,
  snapshot_hash: 'corphash03abcdef1234',
  filing_status: 'DRAFT',
  ca_review_status: 'PENDING_CA_REVIEW',
  is_ca_approved: false,
  completeness_pct: 80.0,
  total_fields: 5,
  populated_fields: 4,
  missing_fields_count: 0,
  requires_review_count: 1,
  validation_errors: [],
  schedules: [
    {
      schedule_id: 'Schedule_BP',
      title: 'Schedule BP — Profit & Gains from Business',
      statutory_section: 'Sec 28-44',
      populated_count: 2,
      missing_count: 0,
      review_count: 0,
      corrected_count: 0,
      fields: [
        {
          field_path: 'business_profession.gross_turnover',
          section_key: 'income_pgbp',
          field_label: 'Gross Business Revenue',
          schedule_id: 'Schedule_BP',
          official_field_id: 'PartA_PL.1',
          official_field_number: 'PartA_PL.1',
          json_schema_path: 'ITR.ITR6.PartA_PL.Revenue',
          value_type: 'currency',
          original_value: 8500000,
          corrected_value: 8650000,
          effective_value: 8650000,
          field_status: 'CA_CORRECTED',
          preparation_state: 'CA_CONFIRMED',
          requirement: 'CONDITIONAL',
          validation_rule: 'non_negative',
          source_document_id: 'doc-pl-03',
          source_document_name: 'profit_loss.pdf',
          source_page_number: 1,
        },
      ],
    },
    {
      schedule_id: 'ITR6_StatutoryPending',
      title: 'ITR-6 Statutory Corporate Schedules (Pending CA / Unsupported)',
      statutory_section: 'Sec 32 / Sec 115JB / Sec 115BAA',
      populated_count: 0,
      missing_count: 0,
      review_count: 1,
      corrected_count: 0,
      fields: [
        {
          field_path: 'corporate.mat_115jb_or_115baa',
          section_key: 'corporate',
          field_label: 'MAT u/s 115JB / Sec 115BAA Election (Unsupported Preview)',
          schedule_id: 'ITR6_StatutoryPending',
          official_field_id: 'ScheduleMAT.BookProfit115JB',
          value_type: 'currency',
          original_value: null,
          effective_value: null,
          field_status: 'REQUIRES_REVIEW',
          preparation_state: 'UNSUPPORTED',
          requirement: 'UNSUPPORTED',
          validation_rule: 'optional',
        },
      ],
    },
  ],
  missing_field_prompts: [],
  clarifications: [],
  computation_summary: {
    is_corporate_preview: true,
    income_summary: CORP_TAX_CALC.income_summary,
    business_financials: CORP_TAX_CALC.business_financials,
    balance_sheet_financials: CORP_TAX_CALC.balance_sheet_financials,
    tax_computation: {
      is_corporate_preview: true,
      recommended_regime: 'CORPORATE_PENDING_CA_INPUT',
      tax_liability_note: CORP_TAX_CALC.tax_liability_note,
    },
  },
  canonical_payload: { is_corporate_preview: true },
  recent_field_audits: [],
}

describe('Sprint 01 Investor MVP UI Integration', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()

    apiClient.setSession({
      access_token: 'test-ca-partner-token',
      role: 'CA_PARTNER',
      actor_id: 'ca-partner-01',
      actor_name: 'CA Vikram Partner',
      firm_id: 'firm-sharma-01',
    })
  })

  it('keeps Real Client Directory empty when signed in with zero clients and isolates Investor Demo Sandbox', async () => {
    const user = userEvent.setup()
    let demoBootstrapped = false

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const method = (init?.method || 'GET').toUpperCase()
      if (url.endsWith('/api/clients')) return jsonRes([])
      if (url.includes('/api/firm/users')) return jsonRes([])
      if (url.includes('/api/firm/operations/queue')) return jsonRes({ items: [] })
      if (url.includes('/api/firm/storage/health')) return jsonRes({ status: 'OK' })
      if (url.includes('/api/demo/bootstrap') && method === 'POST') {
        demoBootstrapped = true
        return jsonRes(DEMO_CLIENTS)
      }
      if (url.includes('/api/demo/clients')) {
        return jsonRes(demoBootstrapped ? DEMO_CLIENTS : [])
      }
      if (url.includes('/api/demo/manifest')) return jsonRes(DEMO_MANIFEST)
      if (url.includes('/api/documents/client/')) return jsonRes([])
      if (url.includes('/api/calculate/client/')) return jsonRes(CORP_TAX_CALC)
      if (url.includes('/api/reconcile/client/')) return jsonRes({ rows: [], source_documents: [] })
      return jsonRes({})
    })

    const DemoTrigger = () => {
      const { setIsGuidedDemoOpen } = useApp()
      return (
        <button type="button" onClick={() => setIsGuidedDemoOpen(true)}>
          Open Guided Demo
        </button>
      )
    }

    render(
      <MemoryRouter>
        <AppProvider>
          <DemoTrigger />
          <FirmClientsModule />
          <GuidedDemoDrawer />
        </AppProvider>
      </MemoryRouter>
    )

    await user.click(screen.getByRole('button', { name: /Open Guided Demo/i }))

    // Real firm directory must NOT inject mock INITIAL_CLIENTS when backend returns []
    await waitFor(() => {
      expect(screen.getByTestId('bootstrap-investor-demo-btn')).toBeInTheDocument()
    })
    expect(screen.queryByText(/DEMO-01/)).not.toBeInTheDocument()

    // Initialize Demo Cases and confirm all 4 isolated demo customers appear with Synthetic Demo Ref
    await user.click(screen.getByTestId('bootstrap-investor-demo-btn'))
    await waitFor(() => {
      expect(screen.getByText(/Rahul Sharma/)).toBeInTheDocument()
      expect(screen.getByText(/Ramesh Kirana Store/)).toBeInTheDocument()
      expect(screen.getByText(/Apex Tech Solutions Pvt Ltd/)).toBeInTheDocument()
      expect(screen.getByText(/Ananya Verma/)).toBeInTheDocument()
      expect(screen.getAllByText(/^Sample File$/i).length).toBe(4)
    })

    // Toggle back to Real Clients -> synthetic demo records hidden cleanly from real directory
    await user.click(screen.getByTestId('toggle-investor-demo-btn'))
    await waitFor(() => {
      expect(screen.queryByText(/Rahul Sharma/)).not.toBeInTheDocument()
    })
  })

  it('accepts multi-format files (.pdf,.csv,.xlsx,.png,.jpg,.jpeg) and excludes follow_up & duplicate_of from initial batch', async () => {
    const user = userEvent.setup()
    const uploadedPaths = []

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/clients')) return jsonRes([])
      if (url.includes('/api/demo/clients')) return jsonRes([DEMO_CLIENTS[1]])
      if (url.includes('/api/demo/bootstrap')) return jsonRes([DEMO_CLIENTS[1]])
      if (url.includes('/api/demo/manifest')) return jsonRes(DEMO_MANIFEST)
      if (url.includes('/api/demo/sample-file')) {
        const parsed = new URL(url, 'http://localhost')
        uploadedPaths.push(parsed.searchParams.get('relative_path'))
        return new Response('Quarter,Sales excluding GST (INR)\nApr-Jun,1050000\n', { status: 200 })
      }
      if (url.includes('/api/documents/upload')) {
        return jsonRes({
          id: 'doc-uploaded-1',
          client_id: 'demo-firm-02_shopkeeper',
          case_id: 'case-demo-02',
          filename: 'sales_register.csv',
          category: 'BUSINESS_RECORD',
          processing_status: 'PARSED',
          extraction_engine: 'DETERMINISTIC_CSV',
          extracted_data: { sales_turnover: 4200000, ledger_fingerprint: 'fp-abc-123' },
        })
      }
      if (url.includes('/api/documents/client/')) return jsonRes([])
      if (url.includes('/api/reconcile/client/')) return jsonRes({ rows: [], source_documents: [] })
      return jsonRes({})
    })

    const DemoTrigger = () => {
      const { setIsGuidedDemoOpen } = useApp()
      return (
        <button type="button" onClick={() => setIsGuidedDemoOpen(true)}>
          Open Guided Demo
        </button>
      )
    }

    const { container } = render(
      <MemoryRouter>
        <AppProvider>
          <DemoTrigger />
          <FirmClientsModule />
          <DocumentIntelligenceModule />
          <GuidedDemoDrawer />
        </AppProvider>
      </MemoryRouter>
    )

    await user.click(screen.getByRole('button', { name: /Open Guided Demo/i }))

    // Bootstrap demo to enter sandbox cleanly with Ramesh Kirana Store
    await waitFor(() => expect(screen.getByTestId('bootstrap-investor-demo-btn')).toBeInTheDocument())
    await user.click(screen.getByTestId('bootstrap-investor-demo-btn'))

    await waitFor(() => {
      expect(screen.getByTestId('load-all-initial-demo-docs')).toBeInTheDocument()
    })

    const fileInput = container.querySelector('input[type="file"]')
    expect(fileInput).toBeTruthy()
    expect(fileInput.getAttribute('accept')).toContain('.csv')
    expect(fileInput.getAttribute('accept')).toContain('.xlsx')
    expect(fileInput.getAttribute('accept')).toContain('.pdf')

    // Click Upload All Initial Documents -> only initial non-duplicate CSV should upload (NOT duplicate .xlsx or follow_up pdf)
    await user.click(screen.getByTestId('load-all-initial-demo-docs'))
    await waitFor(() => {
      expect(uploadedPaths).toEqual(['02_shopkeeper/upload_first/sales_register.csv'])
    })
  })

  it('renders 3-panel ITR Workbench with ITR-6 preview guard and Truthful Engine 2 Corporate Insights', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/clients')) return jsonRes([DEMO_CLIENTS[2]])
      if (url.includes('/api/demo/clients')) return jsonRes([])
      if (url.includes('/api/demo/manifest')) return jsonRes(DEMO_MANIFEST)
      if (url.includes('/api/documents/client/')) {
        return jsonRes([
          {
            id: 'doc-pl-03',
            client_id: 'demo-firm-03_company',
            case_id: 'case-demo-03',
            filename: 'profit_loss.pdf',
            category: 'BUSINESS_RECORD',
            processing_status: 'PARSED',
            extraction_supported: true,
            extraction_engine: 'DETERMINISTIC_PDF',
            page_count: 1,
            extracted_data: { revenue: 8650000, expenses: 7100000, book_profit: 1550000 },
            citations: [{ field_name: 'Revenue', page_number: 1, bounding_box: [10, 20, 100, 35], raw_text: '86,50,000' }],
          },
        ])
      }
      if (url.includes('/api/documents/doc-pl-03/preview')) {
        return jsonRes({
          doc_id: 'doc-pl-03',
          filename: 'profit_loss.pdf',
          preview_type: 'PDF_IMAGE',
          page_count: 1,
        })
      }
      if (url.includes('/api/reconcile/client/')) {
        return jsonRes({
          client_id: 'demo-firm-03_company',
          rows: [],
          source_documents: [{ id: 'doc-pl-03', filename: 'profit_loss.pdf', has_extracted_data: true }],
        })
      }
      if (url.includes('/api/calculate/client/')) return jsonRes(CORP_TAX_CALC)
      if (url.includes('/api/workbench/')) return jsonRes(CORP_WORKBENCH)
      if (url.includes('/api/itr/client/')) {
        return jsonRes({
          client_id: 'demo-firm-03_company',
          recommended_form: 'ITR-6 (Corporate Preview)',
          form_code: 'ITR-6',
          taxpayer_type: 'COMPANY',
          is_eligible: true,
          satisfied_conditions: ['Domestic Company u/s 2(17)'],
          ineligible_forms: [],
        })
      }
      return jsonRes({})
    })

    render(
      <MemoryRouter>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
          <InsightsDeliveryModule />
        </AppProvider>
      </MemoryRouter>
    )

    // 3-panel ITR Workbench renders cleanly with left source viewer, center schedule editor, and right official ITR-6 reference
    await waitFor(() => {
      expect(screen.getByTestId('workbench-3panel-grid')).toBeInTheDocument()
      expect(screen.getByTestId('workbench-source-viewer')).toBeInTheDocument()
      expect(screen.getByTestId('workbench-official-form-panel')).toBeInTheDocument()
      expect(screen.getByTestId('workbench-prep-pdf-btn')).toBeInTheDocument()
      expect(screen.getByTestId('btn-download-prep-pdf')).toBeInTheDocument()
      expect(screen.getAllByText(/Corporate Tax Liability/i).length).toBeGreaterThanOrEqual(1)
    })

    // Official form panel displays ITR-6 statutory preview & copy buttons
    const rightPanel = screen.getByTestId('workbench-official-form-panel')
    expect(within(rightPanel).getByText(/PartA_PL\.1/i)).toBeInTheDocument()

    // Truthful Engine 2 Insights displays Pending CA for corporate preview & real revenue ₹86,50,000 (no fake savings rate)
    await waitFor(() => {
      expect(screen.getAllByText(/Pending CA/i).length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText(/86,50,000/).length).toBeGreaterThanOrEqual(1)
    })
  })
})
