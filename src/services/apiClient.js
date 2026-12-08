/**
 * CA Bharat AI - Frontend API Client
 * Connects React application to FastAPI backend endpoints with:
 * - Signed Bearer token authentication headers
 * - Structured 401/403/HTTP error handling (ApiError)
 * - Client-ID / Case-ID Step 06 extraction & CA field correction endpoints
 * - Zero hardcoded credentials or frontend role overrides
 */

export const getApiBaseUrl = (options = {}) => {
  const env = options.env ?? (typeof import.meta !== 'undefined' ? import.meta.env : undefined)
  if (env?.VITE_API_URL) {
    return env.VITE_API_URL
  }
  const loc = options.location ?? (typeof window !== 'undefined' ? window.location : undefined)
  const hostname = loc?.hostname || ''
  if (hostname === 'localhost') {
    return 'http://localhost:8000'
  }
  if (hostname === '127.0.0.1') {
    return 'http://127.0.0.1:8000'
  }
  if (
    hostname.endsWith('.onrender.com') ||
    loc?.protocol === 'https:' ||
    env?.VITE_LOCAL_ONLY === 'false'
  ) {
    return 'https://ca-bharat-backend.onrender.com'
  }
  const localOnly = env?.VITE_LOCAL_ONLY !== 'false'
  if (localOnly) {
    return 'http://127.0.0.1:8000'
  }
  return 'https://ca-bharat-backend.onrender.com'
}

export const API_BASE_URL = getApiBaseUrl()
export const SESSION_STORAGE_KEY = 'ca_bharat_backend_session_v1'

export class ApiError extends Error {
  constructor(status, detail, code = null, payload = null) {
    const message = ApiError.formatMessage(status, detail)
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.code = code || ApiError.deriveCode(status)
    this.payload = payload
    this.isAuthError = status === 401
    this.isForbiddenError = status === 403
  }

  static deriveCode(status) {
    if (status === 401) return 'UNAUTHORIZED'
    if (status === 403) return 'FORBIDDEN'
    if (status === 404) return 'NOT_FOUND'
    if (status === 400 || status === 422) return 'VALIDATION_ERROR'
    if (status === 503) return 'SERVICE_UNAVAILABLE'
    if (status === 0) return 'NETWORK_ERROR'
    return `HTTP_${status}`
  }

  static formatMessage(status, detail) {
    const normalized =
      typeof detail === 'string' && detail.trim()
        ? detail.trim()
        : Array.isArray(detail)
        ? detail.map((item) => item?.msg || JSON.stringify(item)).join('; ')
        : ''

    if (status === 401) {
      return normalized || 'Authentication required or session expired (401).'
    }
    if (status === 403) {
      return normalized || 'Permission denied for this resource or role (403).'
    }
    if (normalized) return normalized
    return `Request failed with status ${status}`
  }
}

function safeReadSession() {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return null
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function safeWriteSession(sessionData) {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return
    if (!sessionData) {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY)
    } else {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(sessionData))
    }
  } catch {
    // Ignore storage quota/security errors in restricted environments
  }
}

class ApiClient {
  constructor(baseUrl = API_BASE_URL) {
    this.baseUrl = baseUrl.replace(/\/$/, '')
    this._session = safeReadSession()
    this._authErrorListeners = new Set()
    this._lastWarmUpAt = 0
  }

  getSession() {
    return this._session
  }

  getAccessToken() {
    return this._session?.access_token || null
  }

  setSession(sessionData) {
    this._session = sessionData || null
    safeWriteSession(this._session)
    return this._session
  }

  clearSession() {
    this._session = null
    safeWriteSession(null)
  }

  /**
   * Registers a callback invoked when any authenticated request returns 401 or 403.
   * Returns an unsubscribe function.
   */
  onAuthError(listener) {
    if (typeof listener !== 'function') return () => {}
    this._authErrorListeners.add(listener)
    return () => {
      this._authErrorListeners.delete(listener)
    }
  }

  _notifyAuthError(error) {
    for (const listener of this._authErrorListeners) {
      try {
        listener(error)
      } catch {
        // Isolate subscriber errors
      }
    }
  }

  async _fetchRaw(path, options = {}) {
    const {
      method = 'GET',
      body = null,
      headers = {},
      query = null,
      requiresAuth = true,
      clearSessionOn401 = true,
    } = options

    const normalizedPath = path.startsWith('/') ? path : `/${path}`
    const url = new URL(`${this.baseUrl}${normalizedPath}`)
    if (query && typeof query === 'object') {
      Object.entries(query).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
          url.searchParams.append(key, String(value))
        }
      })
    }

    const requestHeaders = { ...headers }
    const token = this.getAccessToken()
    if (token && !requestHeaders.Authorization && !requestHeaders.authorization) {
      requestHeaders.Authorization = `Bearer ${token}`
    }

    if (requiresAuth && !requestHeaders.Authorization && !requestHeaders.authorization) {
      const missingAuthErr = new ApiError(
        401,
        'Authentication required. Please sign in with a valid backend session.'
      )
      this._notifyAuthError(missingAuthErr)
      throw missingAuthErr
    }

    let requestBody = body
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
    if (body !== null && body !== undefined && !isFormData && typeof body !== 'string') {
      if (!requestHeaders['Content-Type']) {
        requestHeaders['Content-Type'] = 'application/json'
      }
      requestBody = JSON.stringify(body)
    }

    let response
    const maxRetries = path === '/health' ? 0 : 2
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        response = await fetch(url.toString(), {
          method,
          headers: requestHeaders,
          body: requestBody,
        })
        if ((response.status === 502 || response.status === 503 || response.status === 504) && attempt < maxRetries) {
          await new Promise((r) => setTimeout(r, 700 * (attempt + 1)))
          continue
        }
        break
      } catch (networkErr) {
        if (attempt < maxRetries) {
          await new Promise((r) => setTimeout(r, 700 * (attempt + 1)))
          continue
        }
        const rawMsg = networkErr?.message || ''
        const friendlyMsg =
          /failed to fetch|networkerror|load failed/i.test(rawMsg)
            ? 'Backend API server is waking up or temporarily unreachable. Please wait a few seconds and click Retry.'
            : rawMsg || 'Unable to reach backend API server.'
        throw new ApiError(0, friendlyMsg)
      }
    }

    if (!response.ok) {
      let errorPayload = null
      let detail = response.statusText
      try {
        const text = await response.text()
        if (text) {
          errorPayload = JSON.parse(text)
          detail = errorPayload?.detail || errorPayload?.message || text
        }
      } catch {
        // Keep statusText if response is not JSON
      }

      const apiError = new ApiError(response.status, detail, null, errorPayload)
      if (response.status === 401 && clearSessionOn401) {
        this.clearSession()
      }
      if (response.status === 401 || response.status === 403) {
        this._notifyAuthError(apiError)
      }
      throw apiError
    }

    return response
  }

  async _request(path, options = {}) {
    const response = await this._fetchRaw(path, options)
    if (response.status === 204) return null
    const text = await response.text()
    if (!text) return null
    try {
      return JSON.parse(text)
    } catch {
      return text
    }
  }

  // ---------------------------------------------------------------------------
  // 1. Health & Authentication
  // ---------------------------------------------------------------------------
  warmUp() {
    if (typeof window === 'undefined' || typeof fetch !== 'function') return
    if (typeof import.meta !== 'undefined' && import.meta.env?.MODE === 'test') return
    const now = Date.now()
    if (now - this._lastWarmUpAt < 90_000) return
    this._lastWarmUpAt = now
    try {
      fetch(`${this.baseUrl}/health`, { method: 'GET', keepalive: true }).catch(() => {})
    } catch {
      // Best-effort pre-warm for cold-started Render instances
    }
  }

  async checkHealth() {
    try {
      const res = await this._request('/health', {
        requiresAuth: false,
        clearSessionOn401: false,
      })
      return { online: true, ...res }
    } catch (err) {
      return { online: false, error: err?.message || 'Backend Unreachable' }
    }
  }

  /**
   * Authenticates against backend POST /api/auth/session with runtime-supplied
   * credentials. Roles and client/case scopes are resolved strictly server-side.
   */
  async authenticateSession({ username, credential }) {
    const session = await this._request('/api/auth/session', {
      method: 'POST',
      requiresAuth: false,
      clearSessionOn401: false,
      body: {
        username: (username || '').trim(),
        credential: credential || '',
      },
    })
    this.setSession(session)
    return session
  }

  async loginWithPassword({ email, password }) {
    const session = await this._request('/api/auth/login', {
      method: 'POST',
      requiresAuth: false,
      clearSessionOn401: false,
      body: {
        email: (email || '').trim(),
        password: password || '',
      },
    })
    this.setSession(session)
    return session
  }

  async registerFirm({ firmName, icaiFrn, partnerName, email, password, icaiMembershipNo, phone }) {
    const session = await this._request('/api/auth/register-firm', {
      method: 'POST',
      requiresAuth: false,
      clearSessionOn401: false,
      body: {
        firm_name: firmName,
        icai_frn: icaiFrn || null,
        partner_name: partnerName,
        email: (email || '').trim(),
        password,
        icai_membership_no: icaiMembershipNo || null,
        phone: phone || null,
      },
    })
    this.setSession(session)
    return session
  }

  async getAuthMe() {
    return this._request('/api/auth/me')
  }

  async logoutSession() {
    if (!this.getAccessToken()) return null
    return this._request('/api/auth/logout', {
      method: 'POST',
      clearSessionOn401: false,
    })
  }

  async previewInvitation(token) {
    return this._request(`/api/auth/invitations/${encodeURIComponent(token)}`, {
      requiresAuth: false,
      clearSessionOn401: false,
    })
  }

  async acceptInvitation({ token, password, fullName = null }) {
    const session = await this._request('/api/auth/invitations/accept', {
      method: 'POST',
      requiresAuth: false,
      clearSessionOn401: false,
      body: {
        token: token.trim(),
        password,
        ...(fullName ? { full_name: fullName } : {}),
      },
    })
    this.setSession(session)
    return session
  }

  // ---------------------------------------------------------------------------
  // 2. Client Master & Step 01 Tax Discovery Intake
  // ---------------------------------------------------------------------------
  async getClients(includeArchived = false) {
    return this._request('/api/clients', {
      query: includeArchived ? { include_archived: 'true' } : null,
    })
  }

  async getClientDeletionImpact(clientId) {
    return this._request(`/api/clients/${encodeURIComponent(clientId)}/deletion-impact`)
  }

  async archiveClient(clientId, reason = '') {
    return this._request(`/api/clients/${encodeURIComponent(clientId)}/archive`, {
      method: 'POST',
      body: { reason: reason || null },
    })
  }

  async restoreClient(clientId) {
    return this._request(`/api/clients/${encodeURIComponent(clientId)}/restore`, {
      method: 'POST',
    })
  }

  async deleteClient(clientId, { confirmPermanentDelete = true, forcePurgeFiled = false } = {}) {
    const query = {}
    if (confirmPermanentDelete) query.confirm_permanent_delete = 'true'
    if (forcePurgeFiled) query.force_purge_filed = 'true'
    return this._request(`/api/clients/${encodeURIComponent(clientId)}`, {
      method: 'DELETE',
      query: Object.keys(query).length ? query : null,
    })
  }

  async clearAllClients(demoMode = false) {
    return this._request('/api/clients', {
      method: 'DELETE',
      query: { demo_mode: demoMode ? 'true' : 'false' },
    })
  }

  async getClientByPan(pan) {
    return this._request(`/api/clients/${encodeURIComponent(pan)}`)
  }

  async getClientIntake(pan) {
    return this._request(`/api/clients/${encodeURIComponent(pan)}/intake`)
  }

  async putClientIntake(pan, intakeData) {
    return this._request(`/api/clients/${encodeURIComponent(pan)}/intake`, {
      method: 'PUT',
      body: intakeData,
    })
  }

  async onboardTaxpayer(taxpayerData) {
    return this._request('/api/clients', {
      method: 'POST',
      body: taxpayerData,
    })
  }

  // ---------------------------------------------------------------------------
  // 3. Step 05 & Step 06 Document Vault, Extraction, Corrections & Verification
  // ---------------------------------------------------------------------------

  /**
   * Retrieves documents strictly by internal client_id & optional case_id.
   * Never exposes PAN in API URLs.
   */
  async getDocumentsByClient(clientId, caseId = null) {
    return this._request(`/api/documents/client/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async uploadDocumentVault({
    file,
    clientId,
    clientPan = null,
    caseId,
    assessmentYear = 'AY 2025-26',
    category,
    checklistItemIds = [],
    notes = '',
    rejectDuplicates = false,
    manualDocumentType = null,
    documentPassword = null,
  }) {
    const formData = new FormData()
    formData.append('file', file)
    if (clientId) formData.append('client_id', clientId)
    if (clientPan) formData.append('client_pan', clientPan)
    if (caseId) formData.append('case_id', caseId)
    formData.append('assessment_year', assessmentYear)
    formData.append('category', category)
    formData.append('checklist_item_ids', JSON.stringify(checklistItemIds))
    formData.append('notes', notes)
    if (rejectDuplicates) formData.append('reject_duplicates', 'true')
    if (manualDocumentType) formData.append('manual_document_type', manualDocumentType)
    if (documentPassword) formData.append('document_password', documentPassword)

    return this._request('/api/documents/upload', {
      method: 'POST',
      body: formData,
    })
  }

  async overrideDocumentClassification(docId, { documentType, documentPassword = null }) {
    return this._request(`/api/documents/${encodeURIComponent(docId)}/classification`, {
      method: 'PATCH',
      body: {
        document_type: documentType,
        ...(documentPassword ? { document_password: documentPassword } : {}),
      },
    })
  }

  async extractAllDocuments({ clientId, caseId = null }) {
    return this._request('/api/documents/extract-all', {
      method: 'POST',
      body: {
        client_id: clientId,
        ...(caseId ? { case_id: caseId } : {}),
      },
    })
  }

  async extractDocumentById(docId, caseId = null) {
    return this._request(`/api/documents/${encodeURIComponent(docId)}/extract`, {
      method: 'POST',
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async correctDocumentField(
    docId,
    fieldKey,
    { correctedValue, correctionReason, caseId = null }
  ) {
    return this._request(
      `/api/documents/${encodeURIComponent(docId)}/fields/${encodeURIComponent(fieldKey)}`,
      {
        method: 'PATCH',
        body: {
          field_key: fieldKey,
          corrected_value: correctedValue,
          correction_reason: correctionReason,
          ...(caseId ? { case_id: caseId } : {}),
        },
      }
    )
  }

  async verifyDocumentField(docId, fieldKey, { caseId = null } = {}) {
    return this._request(
      `/api/documents/${encodeURIComponent(docId)}/fields/${encodeURIComponent(fieldKey)}/verify`,
      {
        method: 'PATCH',
        body: {
          field_key: fieldKey,
          ...(caseId ? { case_id: caseId } : {}),
        },
      }
    )
  }

  async updateDocumentStatus(docId, caReviewStatus, reviewNotes = null, waiveReason = null) {
    return this._request(`/api/documents/${encodeURIComponent(docId)}/status`, {
      method: 'PATCH',
      body: {
        ca_review_status: caReviewStatus,
        review_notes: reviewNotes,
        waive_reason: waiveReason,
      },
    })
  }

  async requestMissingDocuments({
    clientId = null,
    clientPan = null,
    caseId = null,
    checklistItemIds = [],
    customNotes = '',
  }) {
    return this._request('/api/documents/request-missing', {
      method: 'POST',
      body: {
        ...(clientId ? { client_id: clientId } : {}),
        ...(clientPan ? { client_pan: clientPan } : {}),
        ...(caseId ? { case_id: caseId } : {}),
        checklist_item_ids: checklistItemIds,
        custom_notes: customNotes,
      },
    })
  }

  async deleteDocument(docId) {
    return this._request(`/api/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    })
  }

  // Legacy direct extraction endpoints (kept authenticated if invoked directly)
  async extractDocument(file, clientPan, docType = 'form16') {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('client_pan', clientPan)

    const endpoints = {
      form16: '/api/extract/form16',
      form26as: '/api/extract/form26as',
      ais: '/api/extract/ais',
      tis: '/api/extract/ais',
    }
    const target = endpoints[docType.toLowerCase()] || '/api/extract/form16'
    return this._request(target, {
      method: 'POST',
      body: formData,
    })
  }

  // ---------------------------------------------------------------------------
  // 4. 3-Way Reconciliation Matrix (Client-ID & Legacy PAN Routes)
  // ---------------------------------------------------------------------------
  async runBackendReconciliation(clientId, { caseId = null, assessmentYear = '2025-26' } = {}) {
    return this._request(`/api/reconcile/client/${encodeURIComponent(clientId)}/run`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        assessment_year: assessmentYear,
      },
    })
  }

  async getBackendReconciliation(clientId, caseId = null) {
    return this._request(`/api/reconcile/client/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async resolveBackendReconciliationRow(
    clientId,
    rowId,
    { action, caNotes, resolvedValue = null, caseId = null }
  ) {
    return this._request(
      `/api/reconcile/client/${encodeURIComponent(clientId)}/rows/${encodeURIComponent(rowId)}`,
      {
        method: 'PATCH',
        body: {
          action,
          ca_notes: caNotes,
          ...(resolvedValue !== null && resolvedValue !== undefined
            ? { resolved_value: Number(resolvedValue) }
            : {}),
          ...(caseId ? { case_id: caseId } : {}),
        },
      }
    )
  }

  async run3WayReconciliation(clientPan, assessmentYear = '2025-26') {
    return this._request('/api/reconcile/run', {
      method: 'POST',
      body: { client_pan: clientPan, assessment_year: assessmentYear },
    })
  }

  async resolveReconciliationItem({ clientPan, rowId, action, caNotes }) {
    return this._request('/api/reconcile/resolve-item', {
      method: 'POST',
      body: {
        client_pan: clientPan,
        row_id: rowId,
        action,
        ca_notes: caNotes,
      },
    })
  }

  // ---------------------------------------------------------------------------
  // 5. Tax Calculation & CA Sign-Off (Validated Backend Data)
  // ---------------------------------------------------------------------------
  async runBackendTaxCalculation(clientId, { caseId = null, assessmentYear = '2025-26' } = {}) {
    return this._request(`/api/calculate/client/${encodeURIComponent(clientId)}/tax`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        assessment_year: assessmentYear,
      },
    })
  }

  async getBackendTaxCalculation(clientId, caseId = null) {
    return this._request(`/api/calculate/client/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async submitBackendCaSignOff(clientId, { caseId = null, caNotes, chosenRegime }) {
    return this._request(`/api/calculate/client/${encodeURIComponent(clientId)}/sign-off`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        verification_notes: caNotes,
        chosen_regime: chosenRegime,
      },
    })
  }

  async calculateTax(calculationPayload) {
    return this._request('/api/calculate/tax', {
      method: 'POST',
      body: calculationPayload,
    })
  }

  async caSignOff({ clientPan, caNotes, approvedRegime }) {
    return this._request('/api/calculate/ca-sign-off', {
      method: 'POST',
      body: {
        client_pan: clientPan,
        verification_notes: caNotes,
        chosen_regime: approvedRegime,
      },
    })
  }

  async returnTaxComputationForCorrection(clientId, { caseId = null, reason }) {
    return this._request(`/api/calculate/client/${encodeURIComponent(clientId)}/return-for-correction`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        reason,
      },
    })
  }

  async rejectTaxComputation(clientId, { caseId = null, reason }) {
    return this._request(`/api/calculate/client/${encodeURIComponent(clientId)}/reject`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        reason,
      },
    })
  }

  // ---------------------------------------------------------------------------
  // 5b. ITR Selection & Filing Preparation Routes
  // ---------------------------------------------------------------------------
  async getITRSelection(clientId, caseId = null) {
    return this._request(`/api/itr/client/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async evaluateITRSelection(clientId, { caseId = null, overrideAttributes = null } = {}) {
    return this._request(`/api/itr/client/${encodeURIComponent(clientId)}/evaluate`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        ...(overrideAttributes ? { override_attributes: overrideAttributes } : {}),
      },
    })
  }

  async confirmITRSelection(clientId, { caseId = null, confirmedForm, caNotes = '' }) {
    return this._request(`/api/itr/client/${encodeURIComponent(clientId)}/confirm`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        confirmed_form: confirmedForm,
        ca_notes: caNotes,
      },
    })
  }

  async getFilingPackage(clientId, caseId = null) {
    return this._request(`/api/filing/client/${encodeURIComponent(clientId)}/package`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  async validateFilingPackage(clientId, caseId = null) {
    return this._request(`/api/filing/client/${encodeURIComponent(clientId)}/validate`, {
      method: 'POST',
      body: caseId ? { case_id: caseId } : {},
    })
  }

  async downloadFilingPackageJson(clientId) {
    return this._request(`/api/filing/client/${encodeURIComponent(clientId)}/download-json`)
  }

  // ---------------------------------------------------------------------------
  // 6. Regulatory Exports & Audit Logs
  // ---------------------------------------------------------------------------
  getExcelWorkpaperUrl(pan) {
    return `${this.baseUrl}/api/export/workpaper/${encodeURIComponent(pan)}`
  }

  getCbdtJsonUrl(pan) {
    return `${this.baseUrl}/api/export/cbdt-json/${encodeURIComponent(pan)}`
  }

  async downloadExcelWorkpaper(pan) {
    const response = await this._fetchRaw(`/api/export/workpaper/${encodeURIComponent(pan)}`)
    return response.blob()
  }

  async fetchCbdtJson(pan) {
    return this._request(`/api/export/cbdt-json/${encodeURIComponent(pan)}`)
  }

  async getAuditLogs() {
    return this._request('/api/audit/logs')
  }

  async getClientFinancialInsights(clientId, caseId = null) {
    return this._request(`/api/insights/client/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
    })
  }

  // ---------------------------------------------------------------------------
  // 7. Firm Administration, Staff Assignments & Client Portal APIs (Phase 1)
  // ---------------------------------------------------------------------------
  async getFirmProfile() {
    return this._request('/api/firm')
  }

  async listFirmUsers() {
    return this._request('/api/firm/users')
  }

  async createFirmUser({ fullName, full_name, email, password, role = 'CA_STAFF', icaiMembershipNo = null, phone = null }) {
    return this._request('/api/firm/users', {
      method: 'POST',
      body: {
        full_name: fullName || full_name,
        email,
        password,
        role,
        icai_membership_no: icaiMembershipNo,
        phone,
      },
    })
  }

  async updateFirmUser(userId, payload) {
    return this._request(`/api/firm/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      body: payload,
    })
  }

  async deleteFirmUser(userId) {
    return this._request(`/api/firm/users/${encodeURIComponent(userId)}`, {
      method: 'DELETE',
    })
  }

  async listFirmCases() {
    return this._request('/api/firm/cases')
  }

  async createFirmCase(payload) {
    return this._request('/api/firm/cases', {
      method: 'POST',
      body: payload,
    })
  }

  async assignCaseStaff(caseId, staffUserId, assignmentRole = 'STAFF') {
    return this._request(`/api/firm/cases/${encodeURIComponent(caseId)}/assign`, {
      method: 'POST',
      body: {
        staff_user_id: staffUserId,
        assignment_role: assignmentRole,
      },
    })
  }

  async inviteClientToPortal(clientId, { email = null, caseId = null } = {}) {
    return this._request(`/api/firm/clients/${encodeURIComponent(clientId)}/invite`, {
      method: 'POST',
      body: {
        ...(email ? { email } : {}),
        ...(caseId ? { case_id: caseId } : {}),
      },
    })
  }

  async createClientUploadLink(clientId, { caseId = null, expiresHours = 168 } = {}) {
    return this._request(`/api/firm/clients/${encodeURIComponent(clientId)}/upload-link`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        expires_hours: expiresHours,
      },
    })
  }

  async previewClientUploadLink(token) {
    return this._request(`/api/portal/upload-link/${encodeURIComponent(token)}`, {
      requiresAuth: false,
      clearSessionOn401: false,
    })
  }

  async uploadViaClientLink(token, { file, category = 'FORM_16', consentAccepted = true }) {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('category', category)
    formData.append('consent_accepted', consentAccepted ? 'true' : 'false')
    return this._request(`/api/portal/upload-link/${encodeURIComponent(token)}/files`, {
      method: 'POST',
      requiresAuth: false,
      clearSessionOn401: false,
      body: formData,
    })
  }

  async getPortalMe() {
    return this._request('/api/portal/me')
  }

  async getPortalCase(caseId) {
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}`)
  }

  async updatePortalProfile(caseId, payload) {
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}/profile`, {
      method: 'PUT',
      body: payload,
    })
  }

  async submitPortalQuestionnaire(caseId, payload) {
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}/questionnaire`, {
      method: 'PUT',
      body: payload,
    })
  }

  async downloadPortalDocument(caseId, docId) {
    const response = await this._fetchRaw(
      `/api/portal/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(docId)}/download`,
      { method: 'GET' }
    )
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `${docId}.pdf`,
      sha256: response.headers.get('X-File-SHA256') || null,
    }
  }

  async grantPortalConsent(caseId, payload = { otp_confirmed: true }) {
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}/consent`, {
      method: 'POST',
      body: payload,
    })
  }

  async respondPortalClarification(caseId, clarificationId, { responseText, submittedValue = null }) {
    return this._request(
      `/api/portal/cases/${encodeURIComponent(caseId)}/clarifications/${encodeURIComponent(clarificationId)}`,
      {
        method: 'PUT',
        body: {
          response_text: responseText,
          ...(submittedValue !== null && submittedValue !== undefined ? { submitted_value: submittedValue } : {}),
        },
      }
    )
  }

  async confirmPortalIncome(caseId, updates, note = null) {
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}/income-confirm`, {
      method: 'PUT',
      body: {
        updates,
        ...(note ? { note } : {}),
      },
    })
  }

  async uploadPortalDocument(caseId, file, category = 'OTHER_PROOF') {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('category', category)
    return this._request(`/api/portal/cases/${encodeURIComponent(caseId)}/documents`, {
      method: 'POST',
      isMultipart: true,
      body: formData,
    })
  }

  // ---------------------------------------------------------------------------
  // Phase 2: Canonical ITR Preparation Workbench & Registry
  // ---------------------------------------------------------------------------
  async listRegistryVersions() {
    return this._request('/api/workbench/registry/versions')
  }

  async getRegistrySchedules(itrForm = 'ITR-1', assessmentYear = '2025-26') {
    const qs = new URLSearchParams({ itr_form: itrForm, assessment_year: assessmentYear }).toString()
    return this._request(`/api/workbench/registry/schedules?${qs}`)
  }

  async getWorkbenchByClient(clientId, caseId = null, itrForm = null) {
    const params = new URLSearchParams()
    if (caseId) params.set('case_id', caseId)
    if (itrForm) params.set('itr_form', itrForm)
    const qs = params.toString()
    return this._request(`/api/workbench/client/${encodeURIComponent(clientId)}${qs ? `?${qs}` : ''}`)
  }

  async getWorkbenchByCase(caseId, itrForm = null) {
    const qs = itrForm ? `?itr_form=${encodeURIComponent(itrForm)}` : ''
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}${qs}`)
  }

  async updateWorkbenchField(caseId, { fieldPath, action = 'CORRECT', value = null, reason = null }) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/fields`, {
      method: 'PATCH',
      body: {
        field_path: fieldPath,
        action,
        value,
        reason,
      },
    })
  }

  async recalculateWorkbenchCase(caseId) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/recalculate`, {
      method: 'POST',
    })
  }

  async createCaseClarification(caseId, { fieldPath, questionTitle, questionPrompt, caInternalNotes = null }) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/clarifications`, {
      method: 'POST',
      body: {
        field_path: fieldPath,
        question_title: questionTitle,
        question_prompt: questionPrompt,
        ...(caInternalNotes ? { ca_internal_notes: caInternalNotes } : {}),
      },
    })
  }

  async acceptCaseClarification(caseId, clarificationId, { applyValue = null, caInternalNotes = null } = {}) {
    return this._request(
      `/api/workbench/cases/${encodeURIComponent(caseId)}/clarifications/${encodeURIComponent(clarificationId)}/accept`,
      {
        method: 'POST',
        body: {
          ...(applyValue !== null && applyValue !== undefined ? { apply_value: applyValue } : {}),
          ...(caInternalNotes ? { ca_internal_notes: caInternalNotes } : {}),
        },
      }
    )
  }

  // ---------------------------------------------------------------------------
  // Phase 3: Official CBDT Schema Validation, Partner Governance & 11-State Lifecycle
  // ---------------------------------------------------------------------------
  async listOfficialSchemas(assessmentYear = null) {
    return this._request('/api/filing/schemas', {
      query: assessmentYear ? { assessment_year: assessmentYear } : null,
    })
  }

  async validateWorkbenchPackage(caseId) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/validate-package`, {
      method: 'POST',
    })
  }

  async submitCaseForPartnerReview(caseId, remarks = '') {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/submit-for-review`, {
      method: 'POST',
      body: { remarks },
    })
  }

  async partnerApproveCase(caseId, remarks) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/approve`, {
      method: 'POST',
      body: { remarks },
    })
  }

  async partnerReturnCase(caseId, remarks) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/return`, {
      method: 'POST',
      body: { remarks },
    })
  }

  async partnerRejectCase(caseId, remarks) {
    return this._request(`/api/workbench/cases/${encodeURIComponent(caseId)}/reject`, {
      method: 'POST',
      body: { remarks },
    })
  }

  async getFilingLifecycle(caseId) {
    return this._request(`/api/filing/cases/${encodeURIComponent(caseId)}/lifecycle`)
  }

  async markCaseReadyForFiling(caseId, remarks = 'Approved package released for offline portal utility upload.') {
    return this._request(`/api/filing/cases/${encodeURIComponent(caseId)}/ready-for-filing`, {
      method: 'POST',
      body: { remarks },
    })
  }

  async exportOfflineUtilityJson(caseId) {
    const response = await this._fetchRaw(
      `/api/filing/cases/${encodeURIComponent(caseId)}/export-offline-json`,
      { method: 'POST' }
    )
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `ITR_Official_${caseId}.json`,
      lifecycleStatus: response.headers.get('X-Filing-Lifecycle-Status') || 'EXPORTED_FOR_OFFLINE_UTILITY',
      packageChecksum: response.headers.get('X-Package-Checksum') || null,
    }
  }

  async recordExternalSubmission(
    caseId,
    {
      acknowledgement_number,
      submission_date,
      submission_mode = 'INCOME_TAX_PORTAL_OFFLINE_JSON',
      filing_type = 'ORIGINAL_139_1',
      remarks = '',
      move_to_awaiting_verification = true,
    }
  ) {
    return this._request(`/api/filing/cases/${encodeURIComponent(caseId)}/record-submission`, {
      method: 'POST',
      body: {
        acknowledgement_number,
        submission_date,
        submission_mode,
        filing_type,
        remarks,
        move_to_awaiting_verification,
      },
    })
  }

  async uploadAcknowledgementPdf(caseId, file) {
    const formData = new FormData()
    formData.append('file', file)
    return this._request(`/api/filing/cases/${encodeURIComponent(caseId)}/upload-acknowledgement`, {
      method: 'POST',
      body: formData,
    })
  }

  async recordVerificationStatus(
    caseId,
    {
      target_status,
      verification_mode = 'AADHAAR_OTP',
      verification_date = null,
      transaction_id = null,
      portal_outcome_confirmed = false,
      evidence_source = 'CA_REVIEWED_PORTAL_RECEIPT',
      evidence_checksum = null,
      late_filing_consequences = null,
      condonation_approved = false,
      condonation_reason = null,
      condonation_decision = null,
      condonation_decision_date = null,
      condonation_evidence_ref = null,
      defect_notice_ref = null,
      remarks = '',
    }
  ) {
    return this._request(`/api/filing/cases/${encodeURIComponent(caseId)}/record-verification`, {
      method: 'POST',
      body: {
        target_status,
        verification_mode,
        ...(verification_date ? { verification_date } : {}),
        ...(transaction_id ? { transaction_id } : {}),
        portal_outcome_confirmed: Boolean(portal_outcome_confirmed),
        evidence_source,
        ...(evidence_checksum ? { evidence_checksum } : {}),
        ...(late_filing_consequences ? { late_filing_consequences } : {}),
        condonation_approved: Boolean(condonation_approved),
        ...(condonation_reason ? { condonation_reason } : {}),
        ...(condonation_decision ? { condonation_decision } : {}),
        ...(condonation_decision_date ? { condonation_decision_date } : {}),
        ...(condonation_evidence_ref ? { condonation_evidence_ref } : {}),
        ...(defect_notice_ref ? { defect_notice_ref } : {}),
        remarks,
      },
    })
  }

  async downloadAcknowledgementPdf(caseId) {
    const response = await this._fetchRaw(
      `/api/filing/cases/${encodeURIComponent(caseId)}/acknowledgement/download`,
      { method: 'GET' }
    )
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `ITRV_${caseId}.pdf`,
      sha256: response.headers.get('X-File-SHA256') || null,
    }
  }

  // ---------------------------------------------------------------------------
  // Phase 4: Operational Queue, Recon Clarifications, Private Storage & Audit Export
  // ---------------------------------------------------------------------------
  async getOperationsQueue(demoMode = null) {
    return this._request('/api/firm/operations/queue', {
      query: typeof demoMode === 'boolean' ? { demo_mode: demoMode ? 'true' : 'false' } : null,
    })
  }

  async createClarificationFromReconRow(
    clientId,
    rowId,
    { caseId = null, questionPrompt = null, caInternalNotes = null } = {}
  ) {
    return this._request(
      `/api/reconcile/client/${encodeURIComponent(clientId)}/rows/${encodeURIComponent(rowId)}/clarify`,
      {
        method: 'POST',
        body: {
          ...(caseId ? { case_id: caseId } : {}),
          ...(questionPrompt ? { question_prompt: questionPrompt } : {}),
          ...(caInternalNotes ? { ca_internal_notes: caInternalNotes } : {}),
        },
      }
    )
  }

  async downloadVaultDocument(docId) {
    const response = await this._fetchRaw(`/api/documents/${encodeURIComponent(docId)}/download`, {
      method: 'GET',
    })
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `${docId}.pdf`,
      sha256: response.headers.get('X-File-SHA256') || null,
    }
  }

  async getStorageHealth() {
    return this._request('/api/storage/health')
  }

  async verifyFirmStorageIntegrity() {
    return this._request('/api/storage/verify-integrity')
  }

  async exportBackupArchive() {
    const response = await this._fetchRaw('/api/storage/backup', { method: 'POST' })
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : 'ca_bharat_backup.zip',
      sha256: response.headers.get('X-Backup-Archive-SHA256') || null,
    }
  }

  async getFirmRetentionPolicy() {
    return this._request('/api/storage/retention/policy')
  }

  async updateFirmRetentionPolicy({ defaultYears = 6, categoryYears, assessmentYearOverrides, note }) {
    return this._request('/api/storage/retention/policy', {
      method: 'PUT',
      body: {
        default_years: Number(defaultYears) || 6,
        category_years: categoryYears,
        assessment_year_overrides: assessmentYearOverrides,
        note,
      },
    })
  }

  async updateCaseRetention(caseId, { legalHold, retentionYears = 6, documentCategory, reason }) {
    return this._request(`/api/storage/retention/cases/${encodeURIComponent(caseId)}`, {
      method: 'PATCH',
      body: {
        legal_hold: Boolean(legalHold),
        retention_years: Number(retentionYears) || 6,
        document_category: documentCategory || undefined,
        reason,
      },
    })
  }

  async exportCaseAuditBundle(caseId) {
    const response = await this._fetchRaw(`/api/audit/export/${encodeURIComponent(caseId)}`, {
      method: 'GET',
    })
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `audit_trail_${caseId}.json`,
      sha256: response.headers.get('X-Audit-Bundle-SHA256') || null,
    }
  }

  // ---------------------------------------------------------------------------
  // 8. Sprint 01: Isolated Investor Demo Sandbox, Document Preview & Exports
  // ---------------------------------------------------------------------------
  async getDemoClients() {
    return this._request('/api/demo/clients')
  }

  async getClassifiedGstBills(clientId, { caseId = null, classification = null, paymentMode = null, q = null } = {}) {
    const query = {}
    if (caseId) query.case_id = caseId
    if (classification) query.classification = classification
    if (paymentMode) query.payment_mode = paymentMode
    if (q) query.q = q
    return this._request(`/api/documents/client/${encodeURIComponent(clientId)}/gst-bills`, {
      query: Object.keys(query).length ? query : null,
    })
  }

  async bootstrapDemoClients(caseKey = null, { includeAll = true } = {}) {
    const query = {}
    if (caseKey) query.case_key = caseKey
    if (includeAll && !caseKey) query.include_all = 'true'
    return this._request('/api/demo/bootstrap', {
      method: 'POST',
      query: Object.keys(query).length ? query : null,
    })
  }

  async resetDemoClients(caseKey = null, { includeAll = true } = {}) {
    const query = {}
    if (caseKey) query.case_key = caseKey
    if (includeAll && !caseKey) query.include_all = 'true'
    return this._request('/api/demo/reset', {
      method: 'POST',
      query: Object.keys(query).length ? query : null,
    })
  }

  async getDemoManifest() {
    return this._request('/api/demo/manifest')
  }

  async downloadDemoSampleFile(relativePath) {
    const response = await this._fetchRaw('/api/demo/sample-file', {
      method: 'GET',
      query: { relative_path: relativePath },
    })
    const blob = await response.blob()
    const fname = String(relativePath || 'sample.pdf').split(/[\\/]/).pop() || 'sample.pdf'
    return new File([blob], fname, { type: blob.type || 'application/octet-stream' })
  }

  async getDocumentPreview(docId) {
    return this._request(`/api/documents/${encodeURIComponent(docId)}/preview`)
  }

  async getDocumentPageImageBlob(docId, pageNum = 1) {
    const response = await this._fetchRaw(
      `/api/documents/${encodeURIComponent(docId)}/page/${encodeURIComponent(pageNum)}`,
      { method: 'GET' }
    )
    return response.blob()
  }

  async downloadPreparationPdf(caseId, itrForm = null) {
    const response = await this._fetchRaw(
      `/api/workbench/cases/${encodeURIComponent(caseId)}/preparation-pdf`,
      {
        method: 'GET',
        query: itrForm ? { itr_form: itrForm } : null,
      }
    )
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `CA_ITR_Preparation_Report_${caseId}.pdf`,
    }
  }

  async downloadFilingWorksheetPdf(caseId, itrForm = null) {
    const response = await this._fetchRaw(
      `/api/workbench/cases/${encodeURIComponent(caseId)}/filing-worksheet-pdf`,
      {
        method: 'GET',
        query: itrForm ? { itr_form: itrForm } : null,
      }
    )
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : `Filing_Worksheet_${caseId}.pdf`,
    }
  }

  async downloadExcelWorkpaperBundle(pan, caseId = null) {
    return this._downloadBlob(`/api/export/workpaper/${encodeURIComponent(pan)}`, {
      method: 'GET',
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `CA_Audit_Workpaper_${pan}.xlsx`,
    })
  }

  // ---------------------------------------------------------------------------
  // Phase 03–06: Persistent Stage Artifacts, ITR-1 Outputs & Insights Downloads
  // ---------------------------------------------------------------------------
  async _downloadBlob(path, { method = 'GET', query = null, body = null, fallbackFilename = 'download.bin' } = {}) {
    const response = await this._fetchRaw(path, { method, query, body })
    const blob = await response.blob()
    const disp = response.headers.get('Content-Disposition') || ''
    const match = disp.match(/filename="?([^"]+)"?/i)
    return {
      blob,
      filename: match ? match[1] : fallbackFilename,
      sha256: response.headers.get('X-File-SHA256') || response.headers.get('X-Artifact-SHA256') || null,
      version: response.headers.get('X-Artifact-Version') || null,
      artifactId: response.headers.get('X-Artifact-ID') || null,
    }
  }

  async downloadDocumentExtractedJson(docId) {
    return this._downloadBlob(`/api/documents/${encodeURIComponent(docId)}/extracted-json`, {
      fallbackFilename: `${docId}.extracted.json`,
    })
  }

  async downloadDocumentExtractedExcel(docId) {
    return this._downloadBlob(`/api/documents/${encodeURIComponent(docId)}/extracted-excel`, {
      fallbackFilename: `${docId}.extracted.xlsx`,
    })
  }

  async downloadConsolidatedCustomerJson(clientId, caseId = null) {
    return this._downloadBlob(`/api/export/consolidated-json/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `consolidated_${clientId}.json`,
    })
  }

  async listClientArtifacts(clientId, caseId = null, artifactType = null) {
    const query = {}
    if (caseId) query.case_id = caseId
    if (artifactType) query.artifact_type = artifactType
    return this._request(`/api/export/artifacts/client/${encodeURIComponent(clientId)}`, {
      query: Object.keys(query).length ? query : null,
    })
  }

  async downloadArtifactById(artifactId, fallbackFilename = 'artifact.bin') {
    return this._downloadBlob(`/api/export/artifacts/${encodeURIComponent(artifactId)}/download`, {
      fallbackFilename,
    })
  }

  async downloadValidationReport(clientId, caseId = null) {
    return this._downloadBlob(`/api/export/validation-report/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `validation_${clientId}.json`,
    })
  }

  async downloadReconciliationReport(clientId, caseId = null) {
    return this._downloadBlob(`/api/export/reconciliation-report/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `reconciliation_${clientId}.json`,
    })
  }

  async downloadTaxComputationReport(clientId, caseId = null) {
    return this._downloadBlob(`/api/export/tax-computation-report/${encodeURIComponent(clientId)}`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `tax_computation_${clientId}.json`,
    })
  }

  async getItr1Inventory(assessmentYear = '2026-27') {
    return this._request('/api/filing/itr1-inventory', {
      query: { assessment_year: assessmentYear },
    })
  }

  async prepareOfficialItr1(clientId, { caseId = null, assessmentYear = null } = {}) {
    return this._request(`/api/filing/client/${encodeURIComponent(clientId)}/prepare-itr1`, {
      method: 'POST',
      body: {
        ...(caseId ? { case_id: caseId } : {}),
        ...(assessmentYear ? { assessment_year: assessmentYear } : {}),
      },
    })
  }

  async downloadItr1PreparedPdf(clientId, caseId = null) {
    return this._downloadBlob(`/api/filing/client/${encodeURIComponent(clientId)}/itr1-prepared-pdf`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: 'ITR_1_Prepared.pdf',
    })
  }

  async downloadItr1PreparationJson(clientId, caseId = null) {
    return this._downloadBlob(`/api/filing/client/${encodeURIComponent(clientId)}/itr1-preparation-json`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: 'ITR_1_Preparation.json',
    })
  }

  async downloadItr1WorksheetExcel(clientId, caseId = null) {
    return this._downloadBlob(`/api/filing/client/${encodeURIComponent(clientId)}/itr1-worksheet`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: 'ITR_1_Filing_Worksheet.xlsx',
    })
  }

  async downloadItr1ValidationReport(clientId, caseId = null) {
    return this._downloadBlob(`/api/filing/client/${encodeURIComponent(clientId)}/itr1-validation-report`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: 'ITR_1_Validation_Report.json',
    })
  }

  async downloadInsightsPdf(clientId, caseId = null) {
    return this._downloadBlob(`/api/insights/client/${encodeURIComponent(clientId)}/report-pdf`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `Annual_Financial_Insights_${clientId}.pdf`,
    })
  }

  async downloadInsightsJson(clientId, caseId = null) {
    return this._downloadBlob(`/api/insights/client/${encodeURIComponent(clientId)}/report-json`, {
      query: caseId ? { case_id: caseId } : null,
      fallbackFilename: `Annual_Financial_Insights_${clientId}.json`,
    })
  }
}

export const apiClient = new ApiClient()
export default apiClient
