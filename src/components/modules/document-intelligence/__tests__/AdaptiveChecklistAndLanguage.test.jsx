import React from 'react'
import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppProvider } from '../../../../context/AppContext'
import DocumentIntelligenceModule from '../DocumentIntelligenceModule'
import FirmClientsModule from '../../firm-clients/FirmClientsModule'
import WorkflowMainPage from '../../../workflow/WorkflowMainPage'
import { getAdaptiveVaultDropzones } from '../../../../utils/workflowHelper'
import { generateDynamicChecklist } from '../../../../data/intakeSchema'
import { STORAGE_KEYS, saveToStorage } from '../../../../utils/storage'
import { mapBackendITRSelectionToUi } from '../../../../utils/documentMapper'

describe('Customer-Specific Document Checklists, Clean Team/Directory & Regional Languages', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  it('shows Shopkeeper / Kirana Store (Sec 44AD) cards without Form 16, and Salaried cards without Shopkeeper/GST clutter', () => {
    const kiranaClient = {
      id: 'client-kirana',
      name: 'Ramesh Kirana Store',
      pan: 'ABCPK7711M',
      legalType: 'INDIVIDUAL',
      occupationProfile: 'SHOPKEEPER_RETAIL',
      category: 'Individual - Retail Shopkeeper / Kirana Store (Sec 44AD)',
      intakeDiscovery: {
        salary: { hasIncome: 'NO', employers: [] },
        businessProfession: { hasIncome: 'YES', presumptiveElection: '44AD', hasGstin: 'YES' },
      },
    }

    const kiranaSlots = getAdaptiveVaultDropzones(kiranaClient, [])
    const kiranaCats = kiranaSlots.map((s) => s.category)
    expect(kiranaCats).not.toContain('FORM_16')
    expect(kiranaCats).toContain('BUSINESS_RECORD')
    expect(kiranaCats).toContain('BANK_STATEMENT')
    expect(kiranaCats).toContain('GST_RETURN')
    expect(kiranaCats).toContain('FORM_26AS')
    expect(kiranaCats).toContain('AIS')

    const kiranaChecklist = generateDynamicChecklist(kiranaClient, kiranaClient.intakeDiscovery, [])
    expect(kiranaChecklist.every((item) => item.status !== 'RECEIVED')).toBe(true)

    const salariedClient = {
      id: 'client-salaried',
      name: 'Arun Kumar Verma',
      pan: 'ABCPA1092F',
      legalType: 'INDIVIDUAL',
      occupationProfile: 'SALARIED',
      category: 'Individual - Salaried',
      intakeDiscovery: {
        salary: { hasIncome: 'YES' },
        businessProfession: { hasIncome: 'NO' },
      },
    }
    const salariedSlots = getAdaptiveVaultDropzones(salariedClient, [])
    const salariedCats = salariedSlots.map((s) => s.category)
    expect(salariedCats).toContain('FORM_16')
    expect(salariedCats).toContain('FORM_26AS')
    expect(salariedCats).toContain('AIS')
    expect(salariedCats).not.toContain('GST_RETURN')
    expect(salariedCats).not.toContain('BUSINESS_RECORD')

    // Render Document Vault directly for Kirana Store client
    saveToStorage(STORAGE_KEYS.CLIENTS, [kiranaClient])
    saveToStorage(STORAGE_KEYS.ACTIVE_CLIENT_ID, 'client-kirana')

    render(
      <MemoryRouter>
        <AppProvider>
          <DocumentIntelligenceModule />
        </AppProvider>
      </MemoryRouter>
    )

    expect(screen.getByText(/Sales Register & Stock \/ Debtors \/ Creditors \/ Cash Summary/i)).toBeInTheDocument()
    expect(screen.getByText(/Business & Savings Bank Statements/i)).toBeInTheDocument()
    expect(screen.queryByTestId('dropzone-FORM_16')).not.toBeInTheDocument()
  })

  it('removes 7-entity sample clutter and leaves staff empty with single CA Partner', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <AppProvider>
          <FirmClientsModule />
        </AppProvider>
      </MemoryRouter>
    )

    expect(screen.queryByText(/Seed Statutory Entities/i)).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /CA Partner/i }))
    expect(screen.getByText(/CA Rajesh Sharma/i)).toBeInTheDocument()
    expect(screen.queryByText(/Rohan Mehta/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Ananya Joshi/i)).not.toBeInTheDocument()
  })

  it('switches UI labels cleanly to Hindi regional language and persists preference', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <AppProvider>
          <WorkflowMainPage />
        </AppProvider>
      </MemoryRouter>
    )

    const langSelect = screen.getByTestId('landing-language-switcher')
    await user.selectOptions(langSelect, 'hi')

    expect(screen.getByText(/नया ग्राहक जोड़ें/i)).toBeInTheDocument()
    expect(screen.getByText(/मौजूदा ग्राहक चुनें/i)).toBeInTheDocument()
    expect(localStorage.getItem('ca_bharat_language')).toBe('hi')

    const mappedItr = mapBackendITRSelectionToUi({
      recommended_form: 'ITR-4 (Sugam)',
      form_code: 'ITR-4',
      taxpayer_entity: 'Individual (Resident)',
      selection_rationale: 'Presumptive retail business u/s 44AD.',
      ca_review_flags: ['Confirm turnover'],
    })
    expect(mappedItr.selectionReason).toBe('Presumptive retail business u/s 44AD.')
    expect(mappedItr.taxpayerType).toBe('Individual (Resident)')
    expect(mappedItr.missingInformationFlags).toEqual(['Confirm turnover'])
  })
})
