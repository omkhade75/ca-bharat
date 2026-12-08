import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppContext } from '../../../../context/AppContext'
import { computeBackendStageSummary } from '../../../../utils/workspaceStages'
import CustomerWorkspaceBar from '../../../common/CustomerWorkspaceBar'
import TaxReconciliationModule from '../TaxReconciliationModule'
import InsightsDeliveryModule from '../../insights-delivery/InsightsDeliveryModule'
import apiClient from '../../../../services/apiClient'

describe('Phase 06 Full Frontend-Backend Integration Suite', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    apiClient.clearSession()
    if (!URL.createObjectURL) {
      URL.createObjectURL = vi.fn(() => 'blob:mock-url')
    } else {
      vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-url')
    }
    if (!URL.revokeObjectURL) {
      URL.revokeObjectURL = vi.fn()
    } else {
      vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    }
  })

  it('computeBackendStageSummary reflects actual COMPLETED, ATTENTION, and BLOCKED states strictly from backend data', () => {
    const blockedSummary = computeBackendStageSummary({
      activeClient: { id: 'c1', name: 'Test User', pan: 'ZZZPK0000Z', dynamicChecklist: [{ id: 'f16', mandatory: true, status: 'RECEIVED' }] },
      activeTaxCase: { assessmentYear: 'AY 2026-27' },
      activeClientDocs: [
        { id: 'd1', processingStatus: 'PARSED' },
        { id: 'd2', processingStatus: 'PARSING_FAILED' },
      ],
      backendReconciliation: {
        rows: [{ id: 'row-tds-192', isResolved: false }],
      },
      backendTaxComparison: {
        recommendedRegime: 'New Regime',
        taxPayable: 9310,
        financialValidation: {
          findings: [{ finding_code: 'VAL-1', status: 'BLOCKING_ISSUE' }],
        },
      },
      clientArtifacts: [],
    })

    // Stage 3 = ATTENTION (1 parsed, 1 failed), Stage 4 = BLOCKED, Stage 5 = ATTENTION, Stage 8 = BLOCKED
    expect(blockedSummary.stages[0].state).toBe('DONE')
    expect(blockedSummary.stages[2].state).toBe('ATTENTION')
    expect(blockedSummary.stages[3].state).toBe('BLOCKED')
    expect(blockedSummary.stages[4].state).toBe('ATTENTION')
    expect(blockedSummary.stages[7].state).toBe('BLOCKED')
    expect(blockedSummary.stages[8].state).toBe('IN_PROGRESS') // Draft only until approved

    const approvedSummary = computeBackendStageSummary({
      activeClient: { id: 'c1', name: 'Test User', pan: 'ZZZPK0000Z', dynamicChecklist: [{ id: 'f16', mandatory: true, status: 'RECEIVED' }] },
      activeTaxCase: { assessmentYear: 'AY 2026-27', approval: { isApproved: true } },
      activeClientDocs: [{ id: 'd1', processingStatus: 'PARSED' }],
      backendReconciliation: { rows: [{ id: 'row-salary-gross', isResolved: true }] },
      backendTaxComparison: {
        recommendedRegime: 'New Regime',
        caSignOffStatus: 'CA_APPROVED',
        financialValidation: { findings: [{ finding_code: 'VAL-1', status: 'PASSED' }] },
      },
      backendInsights: { status: 'READY' },
      clientArtifacts: [{ artifact_type: 'ITR1_PREPARED_PDF' }],
    })
    expect(approvedSummary.completedCount).toBe(10)
    expect(approvedSummary.stages.every((s) => s.state === 'DONE')).toBe(true)
  })

  it('TaxReconciliationModule exposes CA-friendly PDF, Excel, and Original local deliverables with zero raw JSON downloads', async () => {
    const user = userEvent.setup()
    apiClient.setSession({ access_token: 'tok-partner', role: 'CA_PARTNER', actor_name: 'CA Partner' })

    const origSpy = vi.spyOn(apiClient, 'downloadVaultDocument').mockResolvedValue({ blob: new Blob(['%PDF']), filename: '01_Form_16_Part_A.pdf' })
    const docXlsxSpy = vi.spyOn(apiClient, 'downloadDocumentExtractedExcel').mockResolvedValue({ blob: new Blob(['XLSX']), filename: '01_Form_16.xlsx' })
    const wpSpy = vi.spyOn(apiClient, 'downloadExcelWorkpaperBundle').mockResolvedValue({ blob: new Blob(['XLSX']), filename: 'CA_Audit_Workpaper.xlsx' })
    const pdfSpy = vi.spyOn(apiClient, 'downloadItr1PreparedPdf').mockResolvedValue({ blob: new Blob(['%PDF']), filename: 'ITR_1_Prepared.pdf' })
    const wsPdfSpy = vi.spyOn(apiClient, 'downloadFilingWorksheetPdf').mockResolvedValue({ blob: new Blob(['%PDF']), filename: 'Filing_Worksheet.pdf' })
    const wsXlsxSpy = vi.spyOn(apiClient, 'downloadItr1WorksheetExcel').mockResolvedValue({ blob: new Blob(['XLSX']), filename: 'ITR_1_Filing_Worksheet.xlsx' })
    const insPdfSpy = vi.spyOn(apiClient, 'downloadInsightsPdf').mockResolvedValue({ blob: new Blob(['%PDF']), filename: 'Annual_Insights.pdf' })

    const ctx = {
      activeClient: { id: 'c-gov', name: 'Vikram Kulkarni', pan: 'ZZZPK0000Z', activeAY: 'AY 2026-27', activeCaseId: 'case-gov' },
      activeTaxCase: { caseId: 'case-gov', assessmentYear: 'AY 2026-27', filingForm: 'ITR-1' },
      activeClientDocs: [{ id: 'doc-1', name: '01_Form_16_Part_A.pdf', originalFilename: '01_Form_16_Part_A.pdf', category: 'FORM_16', processingStatus: 'PARSED' }],
      activeWorkflowStage: 'READY_FOR_REVIEW',
      activeWorkflowMeta: { label: 'Ready', colorClasses: '' },
      activeDocBreakdown: { isComplete: true, missingMandatoryCategories: [] },
      activeAy: 'AY 2026-27',
      authSession: { access_token: 'tok-partner', role: 'CA_PARTNER' },
      isStaff: false,
      backendReconciliation: { rows: [{ id: 'r1', item: 'Salary', form16: 2000000, form26AS: 2000000, aisTis: 2000000, isResolved: true, status: 'MATCHED' }] },
      backendTaxComparison: {
        recommendedRegime: 'New Regime',
        caSignOffStatus: 'CA_APPROVED',
        tdsPaid: 198400,
        oldRegime: { grossTotalIncome: 2064000, deductionsBreakdown: {}, totalTaxLiability: 380000, refundAmount: 0, taxDueAmount: 181600 },
        newRegime: { grossTotalIncome: 2064000, deductionsBreakdown: {}, totalTaxLiability: 205710, refundAmount: 0, taxDueAmount: 7310 },
      },
      backendItrSelection: { recommendedForm: 'ITR-1 (Sahaj)' },
      backendFilingPackage: { filingStatus: 'READY_FOR_FILING_DEMO' },
      fetchClientFilingPackage: vi.fn().mockResolvedValue({}),
      recordReportGenerated: vi.fn(),
      t: (k) => k,
    }

    render(
      <MemoryRouter initialEntries={['/tax-reconciliation?tab=CA_SIGN_OFF&stage=9']}>
        <AppContext.Provider value={ctx}>
          <TaxReconciliationModule initialTab="CA_SIGN_OFF" />
        </AppContext.Provider>
      </MemoryRouter>
    )

    expect(screen.getByTestId('filing-download-center')).toBeInTheDocument()
    expect(screen.queryByTestId('dl-center-doc-json')).not.toBeInTheDocument()
    expect(screen.queryByTestId('dl-center-consolidated-json')).not.toBeInTheDocument()
    expect(screen.queryByTestId('dl-center-itr1-prep-json')).not.toBeInTheDocument()

    await user.click(screen.getByTestId('dl-center-orig-doc'))
    await user.click(screen.getByTestId('dl-center-doc-excel'))
    await user.click(screen.getByTestId('dl-center-excel-workpaper'))
    await user.click(screen.getByTestId('dl-center-itr1-prepared-pdf'))
    await user.click(screen.getByTestId('dl-center-filing-worksheet-pdf'))
    await user.click(screen.getByTestId('dl-center-itr1-worksheet'))
    await user.click(screen.getByTestId('dl-center-annual-insights-pdf'))

    await waitFor(() => {
      expect(origSpy).toHaveBeenCalledWith('doc-1')
      expect(docXlsxSpy).toHaveBeenCalledWith('doc-1')
      expect(wpSpy).toHaveBeenCalledWith('ZZZPK0000Z', 'case-gov')
      expect(pdfSpy).toHaveBeenCalledWith('c-gov', 'case-gov')
      expect(wsPdfSpy).toHaveBeenCalledWith('case-gov')
      expect(wsXlsxSpy).toHaveBeenCalledWith('c-gov', 'case-gov')
      expect(insPdfSpy).toHaveBeenCalledWith('c-gov', 'case-gov')
    })
  })

  it('InsightsDeliveryModule downloads real local Annual Financial Insights PDF without browser alert()', async () => {
    const user = userEvent.setup()
    apiClient.setSession({ access_token: 'tok-partner', role: 'CA_PARTNER' })
    const alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {})
    const pdfSpy = vi.spyOn(apiClient, 'downloadInsightsPdf').mockResolvedValue({
      blob: new Blob(['%PDF-1.4']),
      filename: 'Annual_Financial_Insights_c-gov.pdf',
    })
    vi.spyOn(apiClient, 'getClientFinancialInsights').mockResolvedValue({ status: 'READY' })

    const ctx = {
      activeClient: { id: 'c-gov', name: 'Vikram Kulkarni', pan: 'ZZZPK0000Z', legalType: 'INDIVIDUAL', occupationProfile: 'SALARIED' },
      activeTaxCase: { caseId: 'case-gov', assessmentYear: 'AY 2026-27', taxesPaid: {} },
      activeClientDocs: [{ id: 'd1', processingStatus: 'PARSED', category: 'FORM_16' }],
      backendTaxComparison: {
        recommendedRegime: 'New Regime',
        selectedItrForm: 'ITR-1',
        caSignOffStatus: 'CA_APPROVED',
        tdsPaid: 198400,
        taxDueAmount: 7310,
        incomeSummary: { salary: 2000000, otherSources: 64000, grossTotalIncome: 2064000 },
        newRegime: { totalTaxLiability: 205710, taxDueAmount: 7310, refundAmount: 0 },
        financialValidation: { findings: [] },
      },
      backendReconciliation: { rows: [] },
      recordReportGenerated: vi.fn(),
      auditLogs: [],
      firmDetails: { firmName: 'Test Firm', registrationNo: '123456W' },
      activeAy: 'AY 2026-27',
      authSession: { access_token: 'tok-partner', role: 'CA_PARTNER' },
    }

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <InsightsDeliveryModule />
        </AppContext.Provider>
      </MemoryRouter>
    )

    await user.click(screen.getByTestId('insights-open-report-btn'))
    await user.click(screen.getByTestId('insights-download-pdf-btn'))

    await waitFor(() => {
      expect(pdfSpy).toHaveBeenCalledWith('c-gov', 'case-gov')
    })
    expect(alertSpy).not.toHaveBeenCalled()
  })
})
