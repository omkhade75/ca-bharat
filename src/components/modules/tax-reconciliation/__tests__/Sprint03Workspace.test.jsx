import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppContext } from '../../../../context/AppContext'
import CustomerWorkspaceBar from '../../../common/CustomerWorkspaceBar'
import MainDashboard from '../../dashboard/MainDashboard'
import CompleteFormPreparationMode from '../CompleteFormPreparationMode'
import InsightsDeliveryModule from '../../insights-delivery/InsightsDeliveryModule'
import { formatRawPortalCopyValue } from '../../../../utils/formatters'

describe('Sprint 03 Frontend Workspace, Copy, Dashboard & Insights Suite', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('formatRawPortalCopyValue strips INR symbols & commas for portal pasting', () => {
    expect(formatRawPortalCopyValue({ effective_value: 960000, value_type: 'currency', preparation_state: 'EXTRACTED' })).toBe('960000')
    expect(formatRawPortalCopyValue({ effective_value: '₹12,34,567', value_type: 'currency', preparation_state: 'EXTRACTED' })).toBe('1234567')
    expect(formatRawPortalCopyValue({ effective_value: 1850.5, value_type: 'currency', preparation_state: 'CALCULATED' })).toBe('1850.50')
    expect(formatRawPortalCopyValue({ effective_value: 0, value_type: 'currency', preparation_state: 'CALCULATED' })).toBe('0')
    expect(formatRawPortalCopyValue({ effective_value: true, value_type: 'boolean', preparation_state: 'CLIENT_CONFIRMED' })).toBe('YES')
    expect(formatRawPortalCopyValue({ effective_value: null, value_type: 'currency', preparation_state: 'MISSING' })).toBe('')
    expect(formatRawPortalCopyValue({ effective_value: 'PENDING', value_type: 'currency', preparation_state: 'UNSUPPORTED' })).toBe('')
  })

  it('CompleteFormPreparationMode copies raw unformatted value and exposes Filing Worksheet PDF button', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })

    const onWorksheetPdf = vi.fn()
    render(
      <CompleteFormPreparationMode
        workbench={{
          client_name: 'Rahul Sharma',
          client_pan: 'DEMO-01',
          selected_itr_form: 'ITR-1',
          assessment_year: '2026-27',
          populated_fields: 1,
          applicable_fields: 1,
          completeness_pct: 100,
          missing_fields_count: 0,
          requires_review_count: 0,
          schedules: [
            {
              schedule_id: 'Schedule_S',
              title: 'Schedule S — Salary',
              statutory_section: 'Sec 17(1)',
              applicable_count: 1,
              populated_count: 1,
              completeness_pct: 100,
              fields: [
                {
                  field_path: 'salary.salary_17_1',
                  field_label: 'Salary u/s 17(1)',
                  official_field_number: '1(a)',
                  value_type: 'currency',
                  effective_value: 960000,
                  preparation_state: 'EXTRACTED',
                },
              ],
            },
          ],
        }}
        onExitToStudio={() => {}}
        onDownloadPrepPdf={() => {}}
        onDownloadFilingWorksheetPdf={onWorksheetPdf}
        onDownloadExcel={() => {}}
      />
    )

    await userEvent.click(screen.getByTestId('complete-mode-filing-worksheet-btn'))
    expect(onWorksheetPdf).toHaveBeenCalledTimes(1)

    await userEvent.click(screen.getByTestId('complete-copy-salary.salary_17_1'))
    expect(writeText).toHaveBeenCalledWith('960000')
  })

  it('CustomerWorkspaceBar renders 10 stages with backend-derived progress & switching isolation', async () => {
    const setActiveClientId = vi.fn()
    const ctx = {
      clients: [
        { id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01', activeAY: 'AY 2026-27', itrType: 'ITR-1', category: 'Individual - Salaried' },
        { id: 'c2', name: 'Ramesh Kirana', pan: 'DEMO-02', activeAY: 'AY 2026-27', itrType: 'ITR-3', category: 'Retail Proprietorship' },
      ],
      activeClient: { id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01', activeAY: 'AY 2026-27', itrType: 'ITR-1', category: 'Individual - Salaried', isSyntheticDemo: true },
      setActiveClientId,
      activeTaxCase: { assessmentYear: 'AY 2026-27' },
      activeClientDocs: [],
      backendReconciliation: null,
      backendTaxComparison: null,
      operationsQueue: { items: [] },
      activeAy: 'AY 2026-27',
    }

    render(
      <MemoryRouter initialEntries={['/document-intelligence?tab=VAULT&stage=2']}>
        <AppContext.Provider value={ctx}>
          <CustomerWorkspaceBar />
        </AppContext.Provider>
      </MemoryRouter>
    )

    expect(screen.getByTestId('customer-workspace-header')).toBeTruthy()
    for (let i = 1; i <= 10; i++) {
      expect(screen.getByTestId(`stage-step-${i}`)).toBeTruthy()
    }
    // 0 docs uploaded, 0 recon, no CA approval -> only Step 1 (Profile) is verified complete
    expect(screen.getByText(/Progress:/i)).toBeTruthy()
    expect(screen.getByText(/1\/10/i)).toBeTruthy()
    expect(screen.getByTestId('workspace-back-btn')).toBeTruthy()
    expect(screen.getByTestId('workspace-continue-btn')).toBeTruthy()

    await userEvent.selectOptions(screen.getByLabelText('Switch Active Customer'), 'c2')
    expect(setActiveClientId).toHaveBeenCalledWith('c2')
  })

  it('CustomerWorkspaceBar transitions from empty activeClient to populated activeClient without hook-order error', () => {
    const emptyCtx = {
      clients: [],
      activeClient: null,
      setActiveClientId: vi.fn(),
      activeTaxCase: null,
      activeClientDocs: [],
      backendReconciliation: null,
      backendTaxComparison: null,
      operationsQueue: null,
      activeAy: 'AY 2026-27',
    }
    const populatedCtx = {
      ...emptyCtx,
      clients: [{ id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01', itrType: 'ITR-1' }],
      activeClient: { id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01', itrType: 'ITR-1' },
    }

    const { rerender } = render(
      <MemoryRouter initialEntries={['/document-intelligence?tab=VAULT&stage=2']}>
        <AppContext.Provider value={emptyCtx}>
          <CustomerWorkspaceBar />
        </AppContext.Provider>
      </MemoryRouter>
    )
    expect(screen.getByTestId('customer-workspace-empty')).toBeTruthy()

    rerender(
      <MemoryRouter initialEntries={['/document-intelligence?tab=VAULT&stage=2']}>
        <AppContext.Provider value={populatedCtx}>
          <CustomerWorkspaceBar />
        </AppContext.Provider>
      </MemoryRouter>
    )
    expect(screen.getByTestId('customer-workspace-header')).toBeTruthy()
  })

  it('MainDashboard renders 7 genuine backend KPIs without invented metrics', () => {
    const ctx = {
      clients: [{ id: 'c1', name: 'Rahul', pan: 'DEMO-01', itrType: 'ITR-1', status: 'Ready for Review', category: 'Salaried' }],
      activeClient: { id: 'c1', name: 'Rahul', pan: 'DEMO-01' },
      setActiveClientId: vi.fn(),
      documents: [],
      taxCases: [{ clientId: 'c1' }],
      auditLogs: [],
      activeAy: 'AY 2026-27',
      firmDetails: { firmName: 'Test Firm' },
      operationsQueue: {
        summary: {
          total_customers: 4,
          active_tax_cases: 4,
          docs_awaiting_extraction: 2,
          cases_with_missing_docs: 1,
          cases_with_recon_discrepancies: 3,
          awaiting_partner_review: 1,
          cases_with_prepared_workpapers: 2,
        },
        recent_activity: [
          { id: 'l1', actor: 'CA Partner', timestamp: new Date().toISOString(), details: 'Uploaded Form 16', category: 'Vault' },
        ],
        items: [],
      },
      getWorkflowStageForClient: () => 'READY_FOR_CA_REVIEW',
    }

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <MainDashboard />
        </AppContext.Provider>
      </MemoryRouter>
    )

    expect(screen.getByTestId('kpi-total-customers').textContent).toContain('4')
    expect(screen.getByTestId('kpi-docs-awaiting-extraction').textContent).toContain('2')
    expect(screen.getByTestId('kpi-missing-docs-cases').textContent).toContain('1')
    expect(screen.getByTestId('kpi-recon-discrepancies').textContent).toContain('3')
    expect(screen.getByTestId('kpi-awaiting-ca-review').textContent).toContain('1')
    expect(screen.getByTestId('kpi-prepared-workpapers').textContent).toContain('2')
    expect(screen.getByText('Uploaded Form 16')).toBeTruthy()
  })

  it('InsightsDeliveryModule separates Gross Professional Receipts from Book Profit on Freelancer profile', () => {
    const ctx = {
      activeClient: {
        id: 'stu1',
        name: 'Ananya Verma',
        pan: 'DEMO-04',
        occupationProfile: 'STUDENT',
        legalType: 'INDIVIDUAL',
        itrType: 'ITR-3',
      },
      activeTaxCase: { assessmentYear: 'AY 2026-27', taxesPaid: {} },
      activeClientDocs: [{ id: 'd1', processingStatus: 'PARSED', category: 'BANK_STATEMENT' }],
      backendTaxComparison: {
        selectedItrForm: 'ITR-3',
        recommendedRegime: 'New Regime',
        caSignOffStatus: 'DRAFT',
        incomeSummary: { pgbp: 320000, otherSources: 8000, grossTotalIncome: 328000 },
        businessFinancials: { gross_revenue: 0, total_expenses: 0, book_profit: null, gross_professional_receipts: 320000, has_actual_books: false },
        financialValidation: { findings: [] },
      },
      backendReconciliation: { rows: [] },
      auditLogs: [],
      firmDetails: { firmName: 'Test Firm' },
      activeAy: 'AY 2026-27',
    }

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <InsightsDeliveryModule />
        </AppContext.Provider>
      </MemoryRouter>
    )

    expect(screen.getByText(/Gross Professional Receipts & Income/i)).toBeTruthy()
    expect(screen.queryByText(/Book Profit \(PBT\):/i)).toBeNull()
  })

  it('MainDashboard distinguishes none, partial, and review/replacement document completeness counts', () => {
    const ctx = {
      clients: [
        { id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01', itrType: 'ITR-1', status: 'Pending', category: 'Salaried' },
        { id: 'c2', name: 'Amit Patil', pan: 'DEMO-02', itrType: 'ITR-3', status: 'Pending', category: 'Shopkeeper' },
      ],
      activeClient: { id: 'c1', name: 'Rahul Sharma', pan: 'DEMO-01' },
      setActiveClientId: vi.fn(),
      documents: [],
      taxCases: [{ clientId: 'c1' }, { clientId: 'c2' }],
      auditLogs: [],
      activeAy: 'AY 2026-27',
      firmDetails: { firmName: 'Test Firm' },
      operationsQueue: {
        summary: {
          total_customers: 2,
          active_tax_cases: 2,
          docs_awaiting_extraction: 0,
          cases_with_missing_docs: 2,
          cases_with_no_docs: 1,
          cases_with_partial_docs: 1,
          cases_requiring_doc_review_or_replacement: 0,
          cases_with_all_required_docs: 0,
          cases_with_recon_discrepancies: 0,
          awaiting_partner_review: 0,
          cases_with_prepared_workpapers: 1,
        },
        recent_activity: [],
        items: [
          {
            client_id: 'c1',
            documents_total: 1,
            document_completeness_status: 'PARTIALLY_RECEIVED',
            required_docs_received: 1,
            required_docs_total: 3,
            missing_required_docs_count: 2,
            filing_status: 'DRAFT',
            next_action_label: 'Partially collected (1/3 required); awaiting 2 missing document(s)',
          },
          {
            client_id: 'c2',
            documents_total: 0,
            document_completeness_status: 'NONE_RECEIVED',
            required_docs_received: 0,
            required_docs_total: 3,
            missing_required_docs_count: 3,
            filing_status: 'DRAFT',
            next_action_label: 'Collect 3 required taxpayer document(s)',
          },
        ],
      },
      getWorkflowStageForClient: () => 'DOCUMENTS_PENDING',
    }

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <MainDashboard />
        </AppContext.Provider>
      </MemoryRouter>
    )

    expect(screen.getByTestId('kpi-missing-docs-cases').textContent).toContain('1 none • 1 partial • 0 review')
    expect(screen.getByText('Partial (1/3)')).toBeTruthy()
    expect(screen.getByText('None (0/3)')).toBeTruthy()
  })
})
