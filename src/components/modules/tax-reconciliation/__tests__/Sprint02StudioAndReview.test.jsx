import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppProvider, useApp } from '../../../../context/AppContext'
import TaxReconciliationModule from '../TaxReconciliationModule'
import InsightsDeliveryModule from '../../insights-delivery/InsightsDeliveryModule'
import FirmClientsModule from '../../firm-clients/FirmClientsModule'
import GuidedDemoDrawer from '../../../common/GuidedDemoDrawer'
import { apiClient } from '../../../../services/apiClient'

vi.mock('canvas-confetti', () => ({ default: vi.fn() }))

function jsonRes(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const SHOP_CLIENT = {
  id: 'demo-firm-02_shopkeeper',
  pan: 'DEMO-02',
  name: 'Amit Patil',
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
}

const SHOP_RECON = {
  client_id: 'demo-firm-02_shopkeeper',
  case_id: 'case-demo-02',
  client_pan: 'DEMO-02',
  client_name: 'Amit Patil',
  assessment_year: '2026-27',
  total_items: 2,
  total_discrepancies: 1,
  high_risk_count: 0,
  all_reconciled: false,
  data_source: 'BACKEND_EXTRACTED_DOCS',
  source_documents: [{ id: 'doc-sales-02', filename: 'sales_register.csv', has_extracted_data: true }],
  rows: [
    {
      id: 'row-shop-interest',
      category: 'Other Sources Interest',
      discrepancy_category: 'Potential missing income',
      field_label: 'Interest income',
      source_a_label: 'Declared Profile',
      source_b_label: 'AIS / Bank Certificate',
      source_a_value: 12000,
      source_b_value: 18000,
      signed_difference: 6000,
      variance: 6000,
      match_status: 'MISMATCH_VARIANCE',
      notice_risk: 'MEDIUM',
      statutory_rule: 'Sec 56 Savings Interest Reconciliation',
      explanation: 'AIS shows Rs 18,000 vs Rs 12,000 declared.',
      simple_explanation: 'Bank interest certificate shows Rs 6,000 higher savings interest.',
      recommended_action: 'ACCEPT_SOURCE',
      is_resolved: false,
      resolved_value: 18000,
    },
    {
      id: 'row-shop-bank-credits',
      category: 'Bank Credit Classification',
      discrepancy_category: 'Non-income transaction',
      field_label: 'Bank credits vs sales',
      source_a_label: 'Sales Register',
      source_b_label: 'Total Bank Credits',
      source_a_value: 4200000,
      source_b_value: 4268000,
      signed_difference: 68000,
      variance: 68000,
      match_status: 'MISMATCH_VARIANCE',
      notice_risk: 'LOW',
      statutory_rule: 'Exclude Term Loan from Business Turnover',
      explanation: '50000 term loan & 18000 interest excluded.',
      recommended_action: 'CLASSIFY_TRANSACTION',
      is_resolved: true,
      resolved_value: 4200000,
      resolved_by: 'CA Partner',
      ca_notes: 'Loan principal excluded.',
    },
  ],
}

const SHOP_WORKBENCH = {
  canonical_case_id: 'canon-demo-02',
  firm_id: 'firm-sharma-01',
  client_id: 'demo-firm-02_shopkeeper',
  case_id: 'case-demo-02',
  client_pan: 'DEMO-02',
  client_name: 'Amit Patil',
  assessment_year: '2026-27',
  period_type: 'ASSESSMENT_YEAR',
  statutory_version_id: '1961_AY2026_27',
  selected_itr_form: 'ITR-3',
  recommended_itr_form: 'ITR-3',
  recommended_regime: 'NEW_REGIME_115BAC',
  official_schema_version: 'ITR-3_2026_Main_V1.0',
  official_schema_verified: false,
  official_validation_rules_url: 'https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns',
  schema_validation_note: 'Official CBDT AY 2026-27 schedule structure',
  snapshot_version: 2,
  snapshot_hash: 's02hashabcdef12',
  filing_status: 'DRAFT',
  ca_review_status: 'PENDING_CA_REVIEW',
  is_ca_approved: false,
  completeness_pct: 75.0,
  total_fields: 4,
  applicable_fields: 4,
  populated_fields: 3,
  missing_fields_count: 1,
  manual_input_required_count: 1,
  unsupported_fields_count: 0,
  not_applicable_fields_count: 0,
  requires_review_count: 0,
  validation_errors: [],
  schedules: [
    {
      schedule_id: 'Schedule_BP',
      title: 'Business / Profession (PGBP)',
      statutory_section: 'Sec 28 / Part A-PL',
      populated_count: 2,
      missing_count: 0,
      review_count: 0,
      corrected_count: 0,
      applicable_count: 2,
      completeness_pct: 100.0,
      official_reference_section: 'Part A-P&L & Schedule BP',
      fields: [
        {
          field_path: 'business_profession.gross_turnover',
          section_key: 'business_profession',
          field_label: 'Gross Turnover / Sales',
          schedule_id: 'Schedule_BP',
          official_field_id: 'BP.Turnover',
          official_field_number: 'PartA_PL.1',
          json_schema_path: 'ITR3.PARTA_PL.CreditsToPL.SaleOfGoods',
          value_type: 'currency',
          original_value: 4200000,
          effective_value: 4200000,
          field_status: 'AUTO_POPULATED',
          preparation_state: 'EXTRACTED',
          requirement: 'MANDATORY',
          source_document_id: 'doc-sales-02',
          source_document_name: 'sales_register.csv',
          source_page_number: 1,
          source_citation: { row_number: 4 },
        },
        {
          field_path: 'business_profession.net_pgbp_profit',
          section_key: 'business_profession',
          field_label: 'Net Business Book Profit',
          schedule_id: 'Schedule_BP',
          official_field_id: 'BP.Profit',
          official_field_number: 'BP.A1',
          json_schema_path: 'ITR3.ScheduleBP.NetProfit',
          value_type: 'currency',
          original_value: 1100000,
          effective_value: 1100000,
          field_status: 'AUTO_POPULATED',
          preparation_state: 'CALCULATED',
          requirement: 'MANDATORY',
        },
      ],
    },
    {
      schedule_id: 'Schedule_HP',
      title: 'House Property',
      statutory_section: 'Sec 22-24',
      populated_count: 1,
      missing_count: 1,
      review_count: 0,
      corrected_count: 0,
      applicable_count: 2,
      completeness_pct: 50.0,
      official_reference_section: 'Schedule HP — House Property',
      fields: [
        {
          field_path: 'house_property.gross_rent_received',
          section_key: 'house_property',
          field_label: 'Gross Annual Rent Received',
          schedule_id: 'Schedule_HP',
          official_field_id: 'HP.Rent',
          official_field_number: 'AnnualRent',
          value_type: 'currency',
          original_value: 180000,
          effective_value: 180000,
          field_status: 'AUTO_POPULATED',
          preparation_state: 'EXTRACTED',
          requirement: 'CONDITIONAL',
        },
        {
          field_path: 'house_property.municipal_tax_paid',
          section_key: 'house_property',
          field_label: 'Municipal Taxes Paid',
          schedule_id: 'Schedule_HP',
          official_field_id: 'HP.MuniTax',
          official_field_number: 'MunicipalTax',
          value_type: 'currency',
          original_value: null,
          effective_value: null,
          field_status: 'MISSING',
          preparation_state: 'MANUAL_INPUT_REQUIRED',
          requirement: 'CONDITIONAL',
          client_question_prompt: 'Upload municipal tax receipt.',
        },
      ],
    },
  ],
  missing_field_prompts: [],
  clarifications: [],
  computation_summary: {
    income_summary: { gross_total_income: 1235600, income_pgbp: 1100000, income_house_property: 117600, total_other_sources: 18000 },
    business_financials: { gross_revenue: 4200000, total_expenses: 3100000, book_profit: 1100000 },
  },
  canonical_payload: {},
  recent_field_audits: [],
}

describe('Sprint 02 ITR Studio, Complete Form Mode, Review Categories & Insights', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()
    apiClient.setSession({
      access_token: 'test-ca-partner-token',
      role: 'CA_PARTNER',
      actor_id: 'ca-partner-01',
      actor_name: 'CA Sprint02 Partner',
      firm_id: 'firm-sharma-01',
    })
  })

  it('supports bidirectional 3-panel Studio selection, zoom reset, and Complete Form Mode filters/jump', async () => {
    const user = userEvent.setup()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/clients')) return jsonRes([SHOP_CLIENT])
      if (url.includes('/api/demo/clients')) return jsonRes([])
      if (url.includes('/api/documents/client/')) {
        return jsonRes([
          {
            id: 'doc-sales-02',
            client_id: SHOP_CLIENT.id,
            case_id: SHOP_CLIENT.active_case_id,
            filename: 'sales_register.csv',
            category: 'BUSINESS_RECORD',
            processing_status: 'PARSED',
            page_count: 1,
            extracted_data: { sales_turnover: 4200000 },
          },
        ])
      }
      if (url.includes('/api/documents/doc-sales-02/preview')) {
        return jsonRes({
          doc_id: 'doc-sales-02',
          filename: 'sales_register.csv',
          preview_type: 'TABLE',
          page_count: 1,
          line_items: [{ location: 'row 4', description: 'Retail Cash & UPI Sales', amount: 4200000 }],
        })
      }
      if (url.includes('/api/reconcile/client/')) return jsonRes(SHOP_RECON)
      if (url.includes('/api/workbench/')) return jsonRes(SHOP_WORKBENCH)
      if (url.includes('/api/calculate/client/')) {
        return jsonRes({
          client_id: SHOP_CLIENT.id,
          income_summary: SHOP_WORKBENCH.computation_summary.income_summary,
          business_financials: SHOP_WORKBENCH.computation_summary.business_financials,
          recommended_regime: 'NEW_REGIME_115BAC',
        })
      }
      return jsonRes({})
    })

    render(
      <MemoryRouter>
        <AppProvider>
          <TaxReconciliationModule initialTab="ITR_WORKBENCH" />
        </AppProvider>
      </MemoryRouter>
    )

    // 1. Wait for 3-panel Studio and test Zoom controls
    await waitFor(() => {
      expect(screen.getByTestId('workbench-3panel-grid')).toBeInTheDocument()
      expect(screen.getByTestId('source-zoom-in-btn')).toBeInTheDocument()
    })
    await user.click(screen.getByTestId('source-zoom-in-btn'))
    expect(screen.getByTestId('source-zoom-reset-btn')).toHaveTextContent('115%')
    await user.click(screen.getByTestId('source-zoom-reset-btn'))
    expect(screen.getByTestId('source-zoom-reset-btn')).toHaveTextContent('100%')

    // 2. Click official panel field -> updates center/source panel highlight
    const rightPanel = screen.getByTestId('workbench-official-form-panel')
    await user.click(within(rightPanel).getByTestId('official-field-business_profession.gross_turnover'))
    const srcViewer = screen.getByTestId('workbench-source-viewer')
    expect(within(srcViewer).getByText(/Row #4/)).toBeInTheDocument()

    // 3. Toggle Complete Form Preparation Mode & test Search + Incomplete Filter + Next Incomplete Field
    await user.click(screen.getByTestId('open-complete-form-mode-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('complete-form-preparation-mode')).toBeInTheDocument()
    })
    await user.click(screen.getByTestId('complete-form-filter-INCOMPLETE'))
    expect(screen.queryByTestId('complete-schedule-Schedule_BP')).not.toBeInTheDocument()
    expect(screen.getByTestId('complete-schedule-Schedule_HP')).toBeInTheDocument()

    await user.click(screen.getByTestId('complete-form-next-incomplete-btn'))
    expect(within(screen.getByTestId('complete-schedule-Schedule_HP')).getByText(/Municipal Taxes Paid/)).toBeInTheDocument()
  })

  it('displays structured Discrepancy Categories, Before/After card, Draft Insights badge, and Investor cards', async () => {
    const user = userEvent.setup()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/api/clients')) return jsonRes([SHOP_CLIENT])
      if (url.includes('/api/demo/clients')) return jsonRes([])
      if (url.includes('/api/documents/client/')) {
        return jsonRes([{ id: 'd1', filename: 'sales_register.csv', category: 'BUSINESS_RECORD', processing_status: 'PARSED', extracted_data: { sales_turnover: 4200000 } }])
      }
      if (url.includes('/api/reconcile/client/')) return jsonRes(SHOP_RECON)
      if (url.includes('/api/calculate/client/')) {
        return jsonRes({
          client_id: SHOP_CLIENT.id,
          income_summary: SHOP_WORKBENCH.computation_summary.income_summary,
          business_financials: SHOP_WORKBENCH.computation_summary.business_financials,
          recommended_regime: 'NEW_REGIME_115BAC',
          active_tax_liability: 37024,
        })
      }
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
          <TaxReconciliationModule initialTab="RECONCILIATION" />
          <InsightsDeliveryModule />
          <FirmClientsModule />
          <GuidedDemoDrawer />
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('recon-before-after-summary')).toBeInTheDocument()
      expect(screen.getByTestId('recon-category-row-shop-interest')).toHaveTextContent('Potential missing income')
      expect(screen.getByTestId('recon-category-row-shop-bank-credits')).toHaveTextContent('Non-income transaction')
      expect(screen.getByTestId('insights-approval-badge')).toHaveTextContent(/Draft Insights/i)
    })

    // Toggle Guided Demo drawer to inspect all 4 demo scenario cards & click Open without ReferenceError
    await user.click(screen.getByRole('button', { name: /Open Guided Demo/i }))
    await user.click(screen.getByTestId('toggle-investor-demo-btn'))
    await waitFor(() => {
      expect(screen.getByTestId('scenario-card-01_salary')).toBeInTheDocument()
      expect(screen.getByTestId('scenario-card-02_shopkeeper')).toBeInTheDocument()
      expect(screen.getByTestId('scenario-card-03_company')).toBeInTheDocument()
      expect(screen.getByTestId('scenario-card-04_student')).toBeInTheDocument()
    })
    await user.click(within(screen.getByTestId('scenario-card-02_shopkeeper')).getByRole('button'))
  })
})
