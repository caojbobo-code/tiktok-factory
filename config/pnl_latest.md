# Daily P&L — Kim Cát Tâm Điện — 2026-12-25

| Metric | Value |
|---|---|
| GMV | 503,630₫ |
| Orders | 14.0 |
| AOV | 35,974₫ |
| GMV Max ad cost | 293,072₫ |
| GMV Max ad revenue | 505,456₫ |
| Ad ROI | 1.72 |
| Affiliate commission (est) | n/a |
| Platform fee (est) | 142,726₫ |
| COGS (est) | 136,736₫ |
| **Net profit (est)** | **n/a** |

Context: home 7d GMV 4,289,001₫, SKU orders 153.0; GMV Max 2026-12-19 - 2026-12-26: cost 2,935,650₫, revenue 4,546,538₫, ROI 1.55, balance n/a; affiliate 7d GMV n/a, est. commission n/a.

Notes:
- ad cost EXACT from post_overview_stat daily series (2026-12-25)
- affiliate_comm missing (compass yday affiliate_video_gmv or 7d aff_rate unavailable -> kept None, not coerced to 0)
- platform_fee = GMV×20% (blend of 19%/21.5%) + 3,000₫/order
- COGS from landed-cost/price ratio 27.15% of 9 costed SKUs
- net_profit_est kept None due to missing components: ['affiliate_comm']
- ORD_20261226_010 ② reconciled: Compass DOM 19,782,228₫ (Product Card +7514% spike, > 7d 4,289,001₫) quarantined to config/pnl_sanity_error_20261225_archive.json; restored exact post_shop_overview_stat closed-day truth 503,630₫ / 14 orders (sum of 12-19..12-25 == 4,289,001₫ exact).
