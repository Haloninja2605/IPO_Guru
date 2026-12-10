import { createSSRApp } from 'vue'
import { renderToString } from '@vue/server-renderer'
import { describe, expect, it } from 'vitest'
import VerdictCard from './VerdictCard.vue'

describe('VerdictCard', () => {
  it('renders both investment horizons, catalysts, risks, and triggers', async () => {
    const html = await renderToString(
      createSSRApp(VerdictCard, {
        verdict: {
          short_term_verdict: 'SELECTIVE APPLY',
          short_term_rationale: 'Listing demand is uncertain.',
          long_term_verdict: 'INVEST',
          long_term_rationale: 'The business has durable growth.',
          top_3_catalysts: ['Strong order book'],
          top_3_risks: ['Customer concentration'],
          pre_open_triggers: ['Check subscription levels'],
          risk_ownership_note: 'Verify the prospectus before bidding.',
        },
      },
      ),
    )

    expect(html).toContain('SELECTIVE APPLY')
    expect(html).toContain('INVEST')
    expect(html).toContain('Strong order book')
    expect(html).toContain('Customer concentration')
    expect(html).toContain('Check subscription levels')
    expect(html).toContain('Verify the prospectus before bidding.')
  })
})
