// Non-sensitive build metadata exposed via Vite define constants for deployment verification.
/* global __APP_BUILD_VERSION__, __APP_COMMIT_SHA__, __APP_BUILD_DATE__ */

export const BUILD_INFO = {
  version: typeof __APP_BUILD_VERSION__ !== 'undefined' ? __APP_BUILD_VERSION__ : '1.0.0',
  commitSha: typeof __APP_COMMIT_SHA__ !== 'undefined' ? __APP_COMMIT_SHA__ : 'local',
  buildDate: typeof __APP_BUILD_DATE__ !== 'undefined' ? __APP_BUILD_DATE__ : '2026-12-02',
  get label() {
    return `v${this.version} · build ${this.commitSha}`
  },
}
