import { expect, test } from '@playwright/test'

const user = {
  id: 101,
  full_name: 'Example Investor',
  email: 'investor@example.com',
  investor_profile: 'BOTH',
}

const historyItem = {
  id: 101,
  company_name: 'Example IPO',
  segment: 'MAINBOARD',
  price_band: '₹100 - ₹110',
  status: 'COMPLETED',
  short_term_verdict: 'SELECTIVE APPLY',
  long_term_verdict: 'INVEST',
}

const report = {
  extracted: {
    offer: {
      company_name: 'Example IPO',
      segment: 'MAINBOARD',
      cin: 'U12345MH2025PLC000001',
      price_floor: 100,
      price_cap: 110,
      lot_size: 10,
      fresh_issue_shares: 1_000_000,
    },
    financials: [
      {
        period_label: 'FY25',
        months: 12,
        revenue_cr: 100,
        pat_cr: 10,
        cfo_cr: 8,
      },
    ],
    peers: [],
  },
  book_methods: {
    post_issue_shares: 10_000_000,
    pre_ipo_net_worth_cr: 50,
    pre_ipo_debt_cr: 20,
    post_ipo_debt_cr: 20,
    pre_ipo_de_ratio: 0.4,
    latest_fy_pat_cr: 10,
    normalized_fy_pat_cr: 10,
    peer_avg_pe: 20,
    capex_stress_test_status: 'PASS',
    capex_stress_test_note: 'The stress test passes.',
    cfo_to_pat_3yr_pct: 80,
    cumulative_3yr_cfo_cr: 24,
    cash_conversion_status: 'PASS',
    fresh_issue_pct: 80,
    ofs_pct: 20,
  },
  company_scan: {
    business_model_summary: 'A growing consumer business.',
    capacity_utilization_summary: 'Operating at 80% utilization.',
    top_10_customers_pct: 20,
    top_10_suppliers_pct: 15,
    sanctions_and_tariff_risks: [],
    regulatory_and_governance_flags: [],
  },
  sebi_guardrails: [],
  verdict: {
    short_term_verdict: 'SELECTIVE APPLY',
    short_term_rationale: 'Listing demand remains uncertain.',
    long_term_verdict: 'INVEST',
    long_term_rationale: 'The business has durable growth potential.',
    top_3_catalysts: ['Strong order book'],
    top_3_risks: ['Customer concentration'],
    pre_open_triggers: ['Check subscription levels'],
    risk_ownership_note: 'Verify the prospectus before bidding.',
  },
  audit_trace: {
    rubric_version: '2.1',
    formula_derivations: {},
    page_citations: {},
  },
}

test('registers, uploads and reviews an analysis, then exports reports', async ({ page }) => {
  let uploaded = false

  await page.route('**/api/auth/register', (route) =>
    route.fulfill({ status: 201, json: { message: 'Account created.' } }),
  )
  await page.route('**/api/auth/login', (route) =>
    route.fulfill({
      status: 200,
      json: {
        access_token: 'test-access-token',
        refresh_token: 'test-refresh-token',
        user,
      },
    }),
  )
  await page.route('**/api/rhp/history', (route) =>
    route.fulfill({
      status: 200,
      json: { items: uploaded ? [historyItem] : [] },
    }),
  )
  await page.route('**/api/rhp/upload', async (route) => {
    uploaded = true
    await route.fulfill({
      status: 202,
      json: {
        analysis_id: 101,
        task_id: 'analysis-task-101',
        status: 'PENDING',
      },
    })
  })
  await page.route('**/api/tasks/analysis-task-101', (route) =>
    route.fulfill({
      status: 200,
      json: { state: 'SUCCESS', analysis_id: 101, progress: 100 },
    }),
  )
  await page.route('**/api/analysis/101', (route) =>
    route.fulfill({ status: 200, json: { report } }),
  )
  await page.route('**/api/reports/101/excel', (route) =>
    route.fulfill({
      status: 202,
      json: { task_id: 'export-task-101', status: 'PENDING' },
    }),
  )
  await page.route('**/api/reports/101/txt', (route) =>
    route.fulfill({
      status: 202,
      json: { task_id: 'export-task-101', status: 'PENDING' },
    }),
  )
  await page.route('**/api/reports/101/powerbi-kit', (route) =>
    route.fulfill({
      status: 202,
      json: { task_id: 'export-task-101', status: 'PENDING' },
    }),
  )
  await page.route('**/api/reports/tasks/export-task-101**', (route) =>
    route.fulfill({
      status: 200,
      json: {
        state: 'SUCCESS',
        artifact_id: 1,
        artifact_type: 'XLSX',
        download_url: '/api/reports/101/artifacts/1',
      },
    }),
  )
  await page.route('**/api/reports/101/artifacts/1', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/octet-stream',
      body: Buffer.from('mock report artifact'),
    }),
  )
  await page.route('**/api/reports/powerbi/status', (route) =>
    route.fulfill({ status: 200, json: { configured: false } }),
  )

  await page.goto('/register')
  await page.getByLabel('Full name').fill(user.full_name)
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Password', { exact: true }).fill('secure-password')
  await page.getByLabel('Confirm password').fill('secure-password')
  await page.getByLabel(/I agree to the terms/).check()
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('status')).toContainText('Account created.')

  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Password').fill('secure-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'IPO Analysing Agent Dashboard' })).toBeVisible()

  await page.locator('input[type="file"]').setInputFiles({
    name: 'sample.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.4'),
  })
  await page.getByRole('button', { name: 'Run RHP analysis' }).click()
  await page.getByRole('link', { name: 'Open Dashboard' }).waitFor()
  await page.getByRole('link', { name: 'Open Dashboard' }).click()
  await expect(page.getByRole('heading', { name: 'Example IPO' })).toBeVisible()
  await expect(page.getByText('SELECTIVE APPLY', { exact: true }).first()).toBeVisible()

  const excelDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Excel model' }).click()
  expect((await excelDownload).suggestedFilename()).toBe('Example_IPO.xlsx')

  await page.getByRole('button', { name: 'Power BI publish' }).click()
  await expect(page.getByRole('status')).toContainText('not configured')
  const kitDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download Power BI kit (.zip)' }).click()
  expect((await kitDownload).suggestedFilename()).toBe('Example_IPO.zip')

  const auditDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Audit .txt' }).click()
  expect((await auditDownload).suggestedFilename()).toBe('Example_IPO.txt')
})
