# AI Trading Bot Simulator — Free and Open Source

This free, open-source AI trading bot simulator makes an explainable paper decision from daily Bitcoin closing prices. Try fictional market data or import your own CSV. A small machine-learning model trains in your browser and explains why it would go long, go short, or sit out. **No account, API key, or live orders.**

[**Try the simulator →**](https://jlkreiss.github.io/ai-trading-bot-simulator/)

[![Illustrated preview of three fictional outcomes: paper long, paper short, and abstain. No live orders.](assets/paper-decisions.gif)](https://jlkreiss.github.io/ai-trading-bot-simulator/)

## What it does

- **Try it in a minute:** load one of the fictional examples, or open a local CSV with a `date,close` header and 120–2,500 consecutive daily UTC observations. The file stays in your browser.
- **See a fresh paper decision:** the model fits past momentum and volatility, calibrates an error buffer on a later period, and shows its main reasons. Estimated fees and execution costs can make it abstain.
- **Check the numbers yourself:** the separate historical replay reconstructs previously recorded decisions on Kraken BTC perpetual futures using two calculation methods. These are **not** backtest returns for the model that runs in your browser.

## Historical replay: results after costs

| Bitcoin perpetual futures window (UTC) | Reassess every 5 days | Keep the first decision for 10 days |
| --- | ---: | ---: |
| 11–31 December 2025 | −5.55% | −2.18% |
| 1–21 November 2026 | +9.89% | +12.59% |

Each window spans **20 days**, not one calendar month. The journal was recorded before computing the window results. The replay uses a notional of $100, no leverage or reinvestment, 0.05% taker fees plus 0.05% adverse price adjustment per side, and observed hourly funding. The stress case raises adverse execution to 0.10% per side and treats funding conservatively. The maximum drawdown is measured at daily opens; an intraday decline can be larger. No cashback is included. Two separate implementations agree on these inputs; there was no third-party audit, and profitability has not been established.

### Reproduce the accounting

Python 3.10+ and its standard library:

```bash
python -m unittest -v
python prepare_market.py --out market
python replay.py --market-dir market --output verified-report.json
python crosscheck.py --market-dir market
```

The preparation step only reads public [Kraken Futures candles](https://docs.kraken.com/api-reference/candles/market-candles) and [historical funding](https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol=PF_XBTUSD). No market-history files are redistributed in this repository. Inputs must match the recorded SHA-256 fingerprints after normalization. If the exchange no longer serves a matching history, the preparation step stops rather than substituting data. It also accepts official archived JSON via `--raw-dir`: see [replay details](REPLAY.md). The simulator can still be tried with its fictional examples without fetching exchange data.

## FAQ

**Does this AI trading bot place live orders?** No. It is an educational decision simulator, not an execution tool.

**Is it free, and do I need Kraken?** The browser demo is free, runs locally, and requires no exchange account. It uses a small machine-learning model, not a paid LLM service.

**Do the historical returns come from the browser demo?** No. The replay uses a separate, fixed historical decision journal. Past simulated results do not predict future returns.

## Optional: Kraken Pro trading-fee cashback

The Rebel Marketer is a Kraken affiliate and may earn a commission if you use the offer. [See the TRM Kraken cashback offer and check eligibility](https://therebelmarketer00.wixsite.com/the-rebel-marketer/post/kraken-25-percent-cashback-trading-fees). Cashback is for qualifying new customers on eligible trading fees; check the current terms and regional availability. You do not need to register to use this project.

## License

Original code: [MIT](LICENSE). Original explanatory documentation: [CC BY-SA 4.0](DOCUMENTATION-LICENSE.md). No license is granted to third-party market data or trademarks. Not affiliated with or endorsed by Kraken; the affiliate relationship is disclosed above.
