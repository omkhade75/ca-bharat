import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { AppProvider } from '../../../../context/AppContext'
import AppLayout from '../../../layout/AppLayout'
import ClientPortalDashboard from '../ClientPortalDashboard'
import AcceptInvitePage from '../AcceptInvitePage'
import TaxReconciliationModule from '../../tax-reconciliation/TaxReconciliationModule'
import { apiClient } from '../../../../services/apiClient'

vi.mock('canvas-confetti', () => ({ default: vi.fn() }))

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function mockWorkspaceFetch({ clients = [], portalMe = null, portalCase = null, onUpdateProfile = null, onAcceptInvite = null } = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input)
    const method = (init?.method || 'GET').toUpperCase()

    if (url.endsWith('/api/firm')) {
      return jsonResponse({ id: 'firm-sharma-01', name: 'Sharma & Co. Chartered Accountants', icai_frn: 'DEMO012984N' })
    }
    if (url.endsWith('/api/firm/users') || url.endsWith('/api/firm/cases') || url.endsWith('/api/audit/logs')) {
      return jsonResponse([])
    }
    if (url.endsWith('/api/clients')) {
      return jsonResponse(clients)
    }
    if (url.includes('/api/documents/client/')) {
      return jsonResponse([])
    }
    if (url.includes('/api/reconcile/client/')) {
      return jsonResponse({ client_id: clients[0]?.id || 'client-arun-01', items: [] })
    }
    if (url.includes('/api/calculate/client/') || url.includes('/api/itr/client/') || url.includes('/api/filing/client/')) {
      return jsonResponse({ detail: 'Not computed yet' }, 404)
    }
    if (url.endsWith('/api/portal/me')) {
      return jsonResponse(
        portalMe || {
          client_id: 'client-meera-01',
          name: 'Meera Deshmukh',
          cases: [],
        }
      )
    }
    if (url.includes('/api/portal/cases/') && url.endsWith('/profile') && method === 'PUT') {
      const parsed = JSON.parse(init?.body || '{}')
      if (onUpdateProfile) onUpdateProfile(parsed)
      return jsonResponse({ status: 'UPDATED' })
    }
    if (url.includes('/api/portal/cases/')) {
      return jsonResponse(portalCase || {})
    }
    if (url.endsWith('/api/auth/invitations/tok-123') && method === 'GET') {
      return jsonResponse({
        firm_name: 'Delta Chartered LLP',
        client_name: 'Meera Deshmukh',
        masked_pan: 'CCXXXX234C',
        invited_email: 'meera@example.com',
      })
    }
    if (url.endsWith('/api/auth/invitations/accept') && method === 'POST') {
      const parsed = JSON.parse(init?.body || '{}')
      if (onAcceptInvite) onAcceptInvite(parsed)
      return jsonResponse({
        access_token: 'activated-client-jwt',
        token_type: 'bearer',
        actor_id: 'usr-client-meera',
        actor_name: 'Meera Deshmukh',
        role: 'CLIENT',
        firm_id: 'firm-delta-01',
        linked_client_id: 'client-meera-01',
      })
    }

    return jsonResponse({ detail: `Unhandled ${method} ${url}` }, 404)
  })
}

describe('Phase 1: Client Portal, Invite Flow & CA Partner vs Staff RBAC', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    apiClient.clearSession()
    vi.restoreAllMocks()
  })

  it('redirects authenticated CLIENT session away from CA Workspace routes to /portal', async () => {
    apiClient.setSession({
      access_token: 'client-jwt-token',
      token_type: 'bearer',
      actor_id: 'usr-client-01',
      actor_name: 'Meera Deshmukh',
      role: 'CLIENT',
      firm_id: 'firm-sharma-01',
      linked_client_id: 'client-meera-01',
    })
    mockWorkspaceFetch()

    render(
      <MemoryRouter initialEntries={['/firm-clients']}>
        <AppProvider>
          <Routes>
            <Route path="/firm-clients" element={<AppLayout />} />
            <Route path="/portal" element={<div data-testid="client-portal-route">CLIENT_PORTAL_REDIRECTED</div>} />
          </Routes>
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByTestId('client-portal-route')).toHaveTextContent('CLIENT_PORTAL_REDIRECTED')
    })
  })

  it('renders ClientPortalDashboard summary & bank confirmation without exposing internal CA controls', async () => {
    const user = userEvent.setup()
    let updatedProfilePayload = null
    apiClient.setSession({
      access_token: 'client-jwt-token',
      token_type: 'bearer',
      actor_id: 'usr-client-01',
      actor_name: 'Meera Deshmukh',
      role: 'CLIENT',
      firm_id: 'firm-sharma-01',
      linked_client_id: 'client-meera-01',
    })

    mockWorkspaceFetch({
      portalMe: {
        client_id: 'client-meera-01',
        name: 'Meera Deshmukh',
        cases: [
          {
            case_id: 'case-meera-2526',
            assessment_year: '2025-26',
            selected_itr_form: 'ITR-1',
          },
        ],
      },
      portalCase: {
        case_id: 'case-meera-2526',
        assessment_year: '2025-26',
        client_name: 'Meera Deshmukh',
        pan: 'CCCPD1234C',
        firm_name: 'Delta Chartered LLP',
        client_status_label: 'Ready for Review',
        consent_status: 'ACTIVE',
        pending_actions: ['Please verify your refund bank IFSC before filing.'],
        personal_info: {
          email: 'meera@example.com',
          mobile: '+91 98900 11223',
          dob_or_doi: '1991-06-14',
        },
        bank_details: {
          bank_name: 'State Bank of India',
          ifsc_code: 'SBIN0000300',
          account_number: '30019283746',
        },
        tax_summary: {
          recommended_itr_form: 'ITR-1',
          recommended_regime: 'NEW_REGIME_115BAC',
          filing_ready: true,
          gross_total_income: 1200000,
          tds_credits: 95000,
          new_regime_tax: 83200,
          old_regime_tax: 142500,
          refund_due: 11800,
          balance_payable: 0,
        },
        documents: [
          { id: 'doc-1', filename: 'Form16_Meera.pdf', category: 'FORM_16', status_label: 'Verified' },
        ],
      },
      onUpdateProfile: (payload) => {
        updatedProfilePayload = payload
      },
    })

    render(
      <MemoryRouter initialEntries={['/portal']}>
        <AppProvider>
          <Routes>
            <Route path="/portal" element={<ClientPortalDashboard />} />
          </Routes>
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Welcome, Meera Deshmukh/i)).toBeInTheDocument()
    })

    expect(screen.getByText('CCCPD1234C')).toBeInTheDocument()
    expect(screen.getByText('Your Income Tax Summary')).toBeInTheDocument()
    expect(screen.getByText(/CA Partner Approved/i)).toBeInTheDocument()
    expect(screen.getByText('Form16_Meera.pdf')).toBeInTheDocument()

    // Ensure internal CA partner workflow controls are NEVER shown in the client portal
    expect(screen.queryByTestId('btn-ca-signoff')).not.toBeInTheDocument()
    expect(screen.queryByTestId('btn-reject-tax')).not.toBeInTheDocument()
    expect(screen.queryByText(/Return for Correction/i)).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Confirm Personal & Bank Details/i }))
    await waitFor(() => {
      expect(updatedProfilePayload).toMatchObject({
        bank_name: 'State Bank of India',
        bank_ifsc: 'SBIN0000300',
        bank_account_no: '30019283746',
      })
    })
  })

  it('previews a client invite link on /invite/:token and activates Client Portal session', async () => {
    const user = userEvent.setup()
    let acceptedPayload = null
    mockWorkspaceFetch({
      onAcceptInvite: (payload) => {
        acceptedPayload = payload
      },
    })

    render(
      <MemoryRouter initialEntries={['/invite/tok-123']}>
        <AppProvider>
          <Routes>
            <Route path="/invite/:token" element={<AcceptInvitePage />} />
            <Route path="/portal" element={<div data-testid="activated-portal">PORTAL_ACTIVATED</div>} />
          </Routes>
        </AppProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Activate Your Client Portal/i)).toBeInTheDocument()
    })
    expect(screen.getByText('CCXXXX234C')).toBeInTheDocument()

    await user.type(screen.getByLabelText(/Create Portal Password/i), 'ClientSecret!2026')
    await user.type(screen.getByLabelText(/Confirm Password/i), 'ClientSecret!2026')
    await user.click(screen.getByRole('button', { name: /Activate & Open My Portal/i }))

    await waitFor(() => {
      expect(acceptedPayload).toEqual({
        token: 'tok-123',
        password: 'ClientSecret!2026',
        full_name: 'Meera Deshmukh',
      })
      expect(screen.getByTestId('activated-portal')).toHaveTextContent('PORTAL_ACTIVATED')
    })
  })

  it('locks Partner-only Sign-Off, Return for Correction, and Reject controls when signed in as CA_STAFF', async () => {
    const user = userEvent.setup()
    const staffClient = {
      id: 'client-arun-01',
      name: 'Arun Kumar Verma',
      pan: 'ABCPA1092F',
      legal_type: 'INDIVIDUAL',
      occupation_profile: 'SALARIED',
      category: 'Individual - Salaried',
      assessment_year: '2025-26',
      itr_form_type: 'ITR-1 (Sahaj)',
      consent: { status: 'ACTIVE' },
    }
    apiClient.setSession({
      access_token: 'staff-jwt-token',
      token_type: 'bearer',
      actor_id: 'staff-assoc-01',
      actor_name: 'Riya Kulkarni (Staff)',
      role: 'CA_STAFF',
      firm_id: 'firm-sharma-01',
      assigned_client_ids: ['client-arun-01'],
      allowed_case_ids: ['case-arun-ay2526'],
    })
    mockWorkspaceFetch({ clients: [staffClient] })

    render(
      <MemoryRouter initialEntries={['/tax-reconciliation']}>
        <AppProvider>
          <TaxReconciliationModule />
        </AppProvider>
      </MemoryRouter>
    )

    const reviewTab = await screen.findByRole('button', { name: /CA Review, Checklist & Sign-Off/i })
    await user.click(reviewTab)

    await waitFor(() => {
      expect(screen.getByTestId('partner-only-notice')).toHaveTextContent(/CA Partner Authority Required/i)
    })

    expect(screen.getByTestId('btn-return-correction')).toBeDisabled()
    expect(screen.getByTestId('btn-reject-tax')).toBeDisabled()
    expect(screen.getByTestId('btn-ca-signoff')).toBeDisabled()
  })
})
