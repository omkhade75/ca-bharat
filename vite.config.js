import { defineConfig } from 'vite'
import { execSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

function resolveBuildMetadata() {
  let version = '1.0.0'
  try {
    const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8'))
    version = pkg.version || version
  } catch {
    // ignore
  }
  let commitSha = process.env.RENDER_GIT_COMMIT || process.env.GITHUB_SHA || ''
  if (!commitSha) {
    try {
      commitSha = execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()
    } catch {
      commitSha = 'local'
    }
  }
  return {
    version,
    commitSha: String(commitSha).slice(0, 7) || 'local',
    buildDate: new Date().toISOString().slice(0, 10),
  }
}

const buildMeta = resolveBuildMetadata()

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: {
    __APP_BUILD_VERSION__: JSON.stringify(buildMeta.version),
    __APP_COMMIT_SHA__: JSON.stringify(buildMeta.commitSha),
    __APP_BUILD_DATE__: JSON.stringify(buildMeta.buildDate),
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setupTests.js'],
  },
})
