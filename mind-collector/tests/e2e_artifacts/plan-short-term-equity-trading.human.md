# Vibe-search plan: short-term equity trading

## Skeleton

Short-term equity trading spans intraday (scalping/day) to multi-day (swing) horizons on US-listed stocks, drawing on market microstructure, technical and quantitative signal research, execution tooling, disciplined risk sizing, and the regulatory rails (Reg NMS, FINRA 4210) that constrain retail and professional traders alike.

## Topic tree (8 top topics, 72 URLs)

### Market Microstructure & Mechanics
_How quotes, trades, and liquidity providers actually form equity prices on the order book._

- **Microstructure Theory** — Inventory, information, and game-theoretic models of dealer and order-driven markets.
    - [Market Microstructure Theory — Maureen O'Hara (Wiley)](https://www.wiley.com/en-us/Market+Microstructure+Theory-p-x000428524) _[classic]_
      - The canonical textbook on microstructure theory; maps the whole intellectual tree from Kyle to sequential trade models.
    - [Empirical Market Microstructure — Joel Hasbrouck](http://www.acsu.buffalo.edu/~keechung/MGF743/Readings/Hasbrouck's%20book.pdf) _[classic]_
      - Companion empirical reference that grounds theory in actual trade-and-quote data and VAR/impact estimation.
    - [Market Microstructure: Theory and Empirics (LEM WP 1999-19)](https://www.lem.sssup.it/WPLem/files/1999-19.pdf) _[reference]_
      - A compact survey that links theoretical constructs to empirical regularities — good single-sitting primer.
- **Limit Order Book Dynamics** — Queue priority, short-horizon price formation, and modeling of the continuous LOB.
    - [High-Frequency Trading in a Limit Order Book — Avellaneda & Stoikov](https://people.orie.cornell.edu/sfs33/LimitOrderBook.pdf) _[paper]_
      - The standard market-making model; almost every LOB-level short-term trading paper cites it.
    - [Deep Limit Order Book Forecasting: A Microstructural Guide (Quantitative Finance, 2025)](https://www.tandfonline.com/doi/full/10.1080/14697688.2025.2522911) _[recent]_
      - 2025 survey-plus-benchmark of deep-learning LOB forecasting with open-source code — current state of the art for short-horizon prediction.
    - [A Limit Order Book Model for HFT with Rough Volatility (arXiv, 2024)](https://arxiv.org/abs/2412.16850) _[recent]_
      - Recent theoretical LOB model incorporating rough volatility and Hawkes processes; useful for quants modeling intraday price formation.
- **Market Data & Depth of Book** — What Level-1/Level-2/TotalView feeds actually contain and how to read them.
    - [What is Level-2 Market Data? — Databento Microstructure Guide](https://databento.com/microstructure/level-2-market-data) _[reference]_
      - Clean vendor-agnostic explainer distinguishing MBP vs MBO and the mechanics of depth feeds.
    - [Nasdaq TotalView — Full Depth of Book](https://www.nasdaq.com/solutions/data/equities/nasdaq-totalview) _[reference]_
      - The venue's own description of the flagship U.S. depth-of-book feed used by professional short-term traders.
    - [SEC OIEA — Trading Basics (Trading 101)](https://www.sec.gov/files/trading101basics.pdf) _[reference]_
      - Plain-language primer on quotes, trades, and market participants from the SEC's investor education office.

### Short-Term Trading Styles
_The main retail/prop playbooks organized by holding period and catalyst._

- **Day Trading & Scalping** — Intraday strategies that flatten by the close, including very-short-hold scalping.
    - [SEC Investor Publication: Day Trading — Your Dollars at Risk](https://www.sec.gov/about/reports-publications/investorpubsdaytipshtm) _[reference]_
      - Official SEC framing of what day trading is and the risks new traders actually encounter — unusually candid.
    - [FINRA — Day Trading (Investor Education)](https://www.finra.org/investors/investing/investment-products/stocks/day-trading) _[reference]_
      - Authoritative explanation of day-trading mechanics and the (historical) PDT designation from the regulator itself.
    - [SEC Special Study: Report on Day-Trading Broker-Dealers](https://www.sec.gov/news/studies/daytrading.htm) _[classic]_
      - Early regulatory study of day-trading firms that shaped the current rulebook — foundational context.
- **Swing Trading** — Multi-day to multi-week positioning targeting trend continuations and reversals.
    - [VectorVest — Chart Patterns for Swing Trading](https://www.vectorvest.com/blog/swing-trading/swing-trading-patterns/) _[community]_
      - Practical pattern-by-pattern walkthrough of the setups swing traders actually use on daily charts.
    - [Warrior Trading — Swing Trading Strategies for Beginners](https://www.warriortrading.com/swing-trading-strategies/) _[community]_
      - Widely-read retail practitioner guide covering entry/exit rules and watchlist mechanics.
    - [Trade That Swing — Continuation Patterns for Swing Trading](https://tradethatswing.com/how-to-swing-trade-continuation-patterns-in-stocks-and-which-ones-to-trade/) _[community]_
      - Concrete criteria and examples for trading the most common continuation structures — actionable rules rather than vibes.
- **Event-Driven & Earnings** — Short-term return patterns around announcements, especially post-earnings drift.
    - [Post-Earnings-Announcement Drift — Wikipedia](https://en.wikipedia.org/wiki/Post%E2%80%93earnings-announcement_drift) _[reference]_
      - Clean entry point to the PEAD literature with references back to Ball & Brown (1968) and Bernard & Thomas.
    - [Quantpedia — Post-Earnings Announcement Effect](https://quantpedia.com/strategies/post-earnings-announcement-effect) _[reference]_
      - Tradable-strategy framing with backtest parameters, performance, and linked academic papers.
    - [PEAD.txt: Post-Earnings Announcement Drift Using Text (Philadelphia Fed WP, 2021)](https://www.philadelphiafed.org/-/media/frbp/assets/working-papers/2021/wp21-07.pdf) _[paper]_
      - Modern NLP-based extension showing PEAD still exists once you use text features from the earnings call — good bridge from classic anomaly to current practice.

### Technical Analysis
_The pattern/indicator/price-action toolkit most short-term traders learn first._

- **Classical Frameworks & Texts** — The two textbooks that define the vocabulary of modern technical analysis.
    - [Technical Analysis of the Financial Markets — John J. Murphy](https://www.penguinrandomhouse.com/books/350647/technical-analysis-of-the-financial-markets-by-john-j-murphy/) _[classic]_
      - The default reference: trends, patterns, indicators, intermarket analysis in one volume.
    - [Technical Analysis Explained, 5th Ed. — Martin J. Pring](https://www.amazon.com/Technical-Analysis-Explained-Fifth-Successful/dp/0071825177) _[classic]_
      - Complementary to Murphy; stronger on sentiment, breadth, and cycle analysis used by swing traders.
    - [A Tribute to John Murphy (1942–2026) — StockCharts](https://articles.stockcharts.com/article/a-tribute-to-john-murphy-1942-2026/) _[community]_
      - Useful contextual overview of Murphy's legacy and which parts of his framework are still canonical.
- **Candlestick Patterns** — Statistical and visual reference for bar/candle formations and their edge.
    - [Bulkowski on Candlestick Patterns — ThePatternSite](https://thepatternsite.com/CandleEntry.html) _[reference]_
      - Free pattern-by-pattern breakdown with bull/bear performance stats — rare for TA content.
    - [Encyclopedia of Candlestick Charts — Bulkowski (Wiley)](https://onlinelibrary.wiley.com/doi/book/10.1002/9781119202288) _[classic]_
      - The statistically-grounded reference for 103 candlestick formations; the rigorous companion to Nison.
    - [Bulkowski Visual Candlestick Index](https://thepatternsite.com/CandleVisual.html) _[reference]_
      - Visual lookup table — good for training pattern recognition on ambiguous real bars.
- **Classical Chart Patterns** — Head-and-shoulders, triangles, flags, wedges — the structural patterns swing traders live on.
    - [Encyclopedia of Chart Patterns, 3rd Ed. — Bulkowski (Wiley, 2021)](https://www.wiley.com/en-us/Encyclopedia+of+Chart+Patterns,+3rd+Edition-p-9781119739685) _[classic]_
      - Statistical bible of chart patterns; third edition has ~75 patterns with fresh samples and failure-rate analysis.
    - [TraderLion — 9 Best Swing Trading Patterns Every Trader Should Know](https://traderlion.com/technical-analysis/swing-trading-patterns/) _[community]_
      - Modern practitioner-focused distillation targeting short-term equity setups rather than generic TA.
    - [Swing-Trade-Stocks — 4 Profitable Chart Patterns for Swing Traders](https://www.swing-trade-stocks.com/chart-patterns.html) _[community]_
      - Tight, practical checklist of the handful of patterns that drive most real trades — useful filter over the long Bulkowski list.

### Quantitative Short-Term Strategies
_Research-grade short-horizon signals that have survived replication and transaction costs._

- **Momentum & Short-Term Reversal** — The two most-studied short-horizon return anomalies in US equities.
    - [Returns to Buying Winners and Selling Losers — Jegadeesh & Titman (JoF 1993)](https://www.bauer.uh.edu/rsusmel/phd/jegadeesh-titman93.pdf) _[classic]_
      - The original medium-term momentum paper; required reading before any short-horizon momentum work.
    - [Momentum: What Do We Know 30 Years After Jegadeesh & Titman? (2022)](https://link.springer.com/article/10.1007/s11408-022-00417-8) _[recent]_
      - Modern replication-era review covering what still holds, cost-adjusted returns, and risk-based explanations.
    - [Decomposing Short-Term Return Reversal — NY Fed Staff Report 513](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr513.pdf) _[paper]_
      - Clean decomposition of the weekly/monthly reversal into liquidity-provision pay vs. true mispricing components.
- **Pairs Trading & Statistical Arbitrage** — Relative-value trades across correlated/cointegrated equity pairs.
    - [Pairs Trading: Performance of a Relative-Value Arbitrage Rule — Gatev, Goetzmann, Rouwenhorst](http://stat.wharton.upenn.edu/~steele/Courses/434/434Context/PairsTrading/PairsTradingGGR.pdf) _[classic]_
      - The foundational empirical paper for distance-based pairs trading on US stocks, 1962–2002.
    - [Pairs Trading — RFS 2006 (published version)](https://academic.oup.com/rfs/article-abstract/19/3/797/1646694) _[paper]_
      - Peer-reviewed version of the GGR results; cite-able anchor when writing up stat-arb research.
    - [Pairs Trading — Elliott, Van Der Hoek, Malcolm (Quantitative Finance 2005)](http://stat.wharton.upenn.edu/~steele/Courses/434/434Context/PairsTrading/PairsTradingQFin05.pdf) _[paper]_
      - State-space/mean-reverting spread approach — the cointegration-flavored alternative to GGR's distance rule.
- **Building Algorithmic Strategies** — Practitioner-facing books on actually implementing short-term quant strategies.
    - [Algorithmic Trading: Winning Strategies and Their Rationale — Ernest Chan](https://www.wiley.com/en-us/Algorithmic+Trading:+Winning+Strategies+and+Their+Rationale-p-9781118460146) _[classic]_
      - Walks through mean-reversion, momentum, and event-driven strategies with code-level detail.
    - [Quantitative Trading, 2nd Ed. — Ernest Chan](https://www.wiley.com/en-us/Quantitative+Trading:+How+to+Build+Your+Own+Algorithmic+Trading+Business,+2nd+Edition-p-9781119800064) _[classic]_
      - Second edition updates backtests with Python/R and adds ML regime-detection — good modern on-ramp.
    - [epchan.com — Author Page for Ernest Chan's Books](https://epchan.com/books) _[reference]_
      - Errata, code, and supporting materials from the author — worth having alongside either book.

### Execution & Market Access
_How orders actually reach the market and how large/fast traders minimize cost._

- **Order Types** — Market, limit, stop, stop-limit, and trailing — plus when each is dangerous.
    - [Investor.gov — Types of Orders](https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/types-orders) _[reference]_
      - The SEC's plain-English reference; covers the core order types every retail short-term trader must know.
    - [SEC Investor Bulletin — Stop, Stop-Limit, and Trailing Stop Orders](https://www.sec.gov/oiea/investor-alerts-bulletins/ib_stoporders.html) _[reference]_
      - Explains subtle behaviors of stop orders during volatile opens/closes — where most retail stops get hit badly.
    - [FINRA — Order Types](https://www.finra.org/investors/investing/investment-products/stocks/order-types) _[reference]_
      - Complementary regulator-perspective overview that covers TIF qualifiers (day, GTC, IOC, FOK).
- **Execution Algorithms (VWAP/TWAP/IS)** — Scheduled and dynamic algorithms for working large orders without moving the tape.
    - [A Brief History of Implementation Shortfall — Quantitative Brokers](https://www.quantitativebrokers.com/blog/a-brief-history-of-implementation-shortfall) _[reference]_
      - Industry overview of how Perold's IS framework became the dominant cost metric, and how algos are built to minimize it.
    - [VWAP Execution as an Optimal Strategy — Frei & Westray (arXiv)](https://arxiv.org/pdf/1408.6118) _[paper]_
      - Shows formally when VWAP actually is optimal and when it isn't — important mental model for anyone using VWAP algos.
    - [Optimizing Your Trades: VWAP, TWAP, and Other Models — Blockhouse](https://medium.com/blockhouse/optimizing-your-trades-how-vwap-twap-and-other-models-can-improve-execution-00c99688f0b1) _[community]_
      - Accessible side-by-side comparison of the scheduling algorithms used in production by agency brokers.
- **High-Frequency Trading & Market Making** — The professional counterparty to most short-term retail flow.
    - [SEC — High-Frequency Trading Market Structure Resources](https://www.sec.gov/file/high-frequency-trading-market-structure) _[reference]_
      - Regulator-curated landing page linking DERA working papers and policy notes on HFT.
    - [SEC DERA — Equity Market Structure Literature Review Part II: HFT](https://www.sec.gov/marketstructure/research/hft_lit_review_march_2014.pdf) _[paper]_
      - Best single synthesis of the academic HFT literature; still the most-cited SEC staff paper on the topic.
    - [CRS R43608 — High-Frequency Trading: Background, Concerns, Regulatory Developments](https://www.congress.gov/crs-product/R43608) _[reference]_
      - Congressional Research Service explainer — neutral, up-to-date policy context useful for practitioners.

### Risk Management
_Sizing trades, validating edges, and keeping drawdowns survivable._

- **Position Sizing & Kelly** — Growth-optimal and fractional-Kelly sizing for trading edges.
    - [Kelly Criterion — Wikipedia](https://en.wikipedia.org/wiki/Kelly_criterion) _[reference]_
      - Well-maintained entry point with formulas, fractional-Kelly, and links to Thorp's and MacLean/Ziemba's work.
    - [Practical Implementation of the Kelly Criterion (Frontiers, 2020)](https://www.frontiersin.org/journals/applied-mathematics-and-statistics/articles/10.3389/fams.2020.577050/pdf) _[paper]_
      - Applies Kelly with realistic estimation error and constraints — closer to what a trader actually faces than textbook Kelly.
    - [Sizing the Risk: Kelly, VIX, and Hybrid Approaches (arXiv, 2025)](https://arxiv.org/pdf/2508.16598) _[recent]_
      - Recent hybrid-Kelly sizing paper combining volatility signals with growth-optimal criteria — relevant for short-term traders in variable-vol regimes.
- **Backtesting & Overfitting** — Why most discovered edges don't survive out-of-sample and how to measure that.
    - [The Probability of Backtest Overfitting — Bailey, Borwein, López de Prado, Zhu](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253) _[paper]_
      - Defines PBO and Deflated Sharpe Ratio — the tools for detecting selection bias in strategy research.
    - [Pseudo-Mathematics and Financial Charlatanism (AMS Notices)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2308659) _[paper]_
      - Shows concretely how few trials it takes to manufacture a backtest with Sharpe > 1 under the null of no edge.
    - [Backtest Overfitting in the Machine Learning Era (2024)](https://www.sciencedirect.com/science/article/abs/pii/S0950705124011110) _[recent]_
      - Modern comparison of out-of-sample methods (purged CV, combinatorial CV) on synthetic controlled data — current best practice.
- **Margin, Stops & Drawdown Controls** — The rules and instruments that cap per-trade and per-account loss.
    - [SEC — Margin Rules for Day Trading](https://www.sec.gov/files/daytrading.pdf) _[reference]_
      - Exactly what equity/buying-power rules apply to pattern day traders under FINRA 4210 — official summary.
    - [SEC Investor Bulletin — Stop, Stop-Limit, and Trailing Stop Orders](https://www.sec.gov/resources-investors/investor-alerts-bulletins/stop-stop-limits-trading-stop-orders) _[reference]_
      - Explains the specific failure modes (gaps, halts, illiquid opens) that break naive stop-loss plans.
    - [Fidelity — Day Trading Margin](https://www.fidelity.com/learning-center/trading-investing/trading/day-trading-margin) _[community]_
      - Broker-perspective walkthrough with real calculations of day-trading buying power — complements the regulator docs.

### Trader Psychology & Behavioral Finance
_Why traders systematically hurt their own returns and what the research says to do about it._

- **Trading Psychology (Practitioner)** — Discipline, probabilistic thinking, and the mental game of execution.
    - [Trading in the Zone — Mark Douglas](https://www.amazon.com/Trading-Zone-Confidence-Discipline-Attitude/dp/0735201447) _[classic]_
      - The most-cited trading-psychology book; frames trading as probabilistic pattern execution rather than prediction.
    - [Trading in the Zone — Goodreads overview](https://www.goodreads.com/book/show/253516.Trading_in_the_Zone) _[reference]_
      - Useful to see the structure of arguments and reader reactions before committing to the full book.
    - [Book Summary — Trading in the Zone (ReadinGraphics)](https://readingraphics.com/book-summary-trading-in-the-zone/) _[community]_
      - Concise summary of Douglas's core ideas for fast ingestion.
- **Retail Investor Performance** — Empirical evidence on what happens when individuals trade actively.
    - [Trading Is Hazardous to Your Wealth — Barber & Odean (SSRN)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=219228) _[classic]_
      - Landmark evidence that most-active retail accounts underperform the market by ~650bps a year.
    - [Trading Is Hazardous — final PDF (Haas/Berkeley)](https://faculty.haas.berkeley.edu/odean/papers%20current%20versions/individual_investor_performance_final.pdf) _[paper]_
      - Author-hosted final version of the paper with full methodology, tables, and household-level turnover data.
    - [Trading Is Hazardous — Journal of Finance (2000)](https://onlinelibrary.wiley.com/doi/abs/10.1111/0022-1082.00226) _[paper]_
      - Canonical citation of record for the published version.
- **Loss Aversion & Cognitive Biases** — The behavioral economics that underpins overtrading, disposition effect, and tilt.
    - [Prospect Theory: An Analysis of Decision under Risk — Kahneman & Tversky (1979)](https://web.mit.edu/curhan/www/docs/Articles/15341_Readings/Behavioral_Decision_Theory/Kahneman_Tversky_1979_Prospect_theory.pdf) _[classic]_
      - The source paper for loss aversion, reference dependence, and probability weighting — all directly relevant to trader behavior.
    - [Thirty Years of Prospect Theory in Economics: A Review (JEP, 2013)](https://www.aeaweb.org/articles?id=10.1257%2Fjep.27.1.173) _[paper]_
      - Barberis's review summarizing where prospect theory has held up empirically — including in finance applications.
    - [Prospect Theory — Wikipedia](https://en.wikipedia.org/wiki/Prospect_theory) _[reference]_
      - Clean conceptual overview linking to the disposition effect and related trading-specific biases.

### Regulation & Market Structure
_The regulatory layer that shapes what short-term equity trading actually looks like in the US._

- **Regulation NMS** — The 2005 rule set governing order protection, access, market data, and sub-penny pricing.
    - [SEC — Regulation NMS (Official Page)](https://www.sec.gov/rules-regulations/2005/06/regulation-nms) _[reference]_
      - The regulator's own index of the Reg NMS rules and subsequent amendments.
    - [SEC Final Rule: Regulation NMS (Release 34-51808)](https://www.sec.gov/files/rules/final/34-51808.pdf) _[classic]_
      - The adopting release — the authoritative text of Rules 610, 611, 612 and the market data rules.
    - [Regulation NMS — Wikipedia](https://en.wikipedia.org/wiki/Regulation_NMS) _[reference]_
      - Useful plain-language orientation with pointers back into the primary documents.
- **Pattern Day Trader Rule & FINRA 4210** — The margin regime that has defined retail short-term trading since 2001, now being overhauled.
    - [Pattern Day Trader — Wikipedia](https://en.wikipedia.org/wiki/Pattern_day_trader) _[reference]_
      - Up-to-date summary of the PDT definition, $25k equity minimum, and 4×-maintenance buying power.
    - [Federal Register — FINRA Filing to Replace Day-Trading Margin with Intraday Margin (2026)](https://www.federalregister.gov/documents/2026/01/14/2026-00519/self-regulatory-organizations-financial-industry-regulatory-authority-inc-notice-of-filing-of-a) _[recent]_
      - Primary source on the FINRA 4210 amendment eliminating the PDT designation — current regulatory state.
    - [FINRA Regulatory Notice 24-13](https://www.finra.org/rules-guidance/notices/24-13) _[reference]_
      - FINRA's own notice setting up the rule change; essential for understanding what replaces PDT in practice.
- **HFT Policy & Meme-Stock Market Structure** — The post-Flash-Crash and post-GameStop regulatory record on modern short-term market structure.
    - [SEC Staff Report — Equity and Options Market Structure Conditions in Early 2021](https://www.sec.gov/files/staff-report-equity-options-market-struction-conditions-early-2021.pdf) _[reference]_
      - The regulator's official post-mortem on the GameStop episode and its implications for retail short-term trading.
    - [Ad Hoc Academic Committee Report on Equity and Options Market Structure in Early 2021 (SSRN)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4030179) _[paper]_
      - Academic counter-report (Mitts, Glosten, Brogaard, et al.) challenging key SEC conclusions on short and gamma squeezes.
    - [An Academic Critique of the SEC's GameStop Report (Columbia Blue Sky Blog)](https://clsbluesky.law.columbia.edu/2022/02/22/an-academic-critique-of-the-secs-gamestop-report/) _[community]_
      - Readable summary of where the academic committee disagrees with the SEC — useful for forming an informed view quickly.

## Notes

Scope is US cash equities; options-specific mechanics are referenced only where they feed equity price dynamics (e.g., gamma/meme events). Futures and FX short-term trading are excluded. Classic academic anchors (Jegadeesh-Titman, Gatev et al., Almgren-Chriss, Barber-Odean, Kahneman-Tversky) are mixed with recent (2024-2026) LOB/ML execution papers and current regulatory materials (FINRA 4210 filing, 2026 PDT change). Some subtopics intentionally favor official SEC/FINRA sources over commercial blogs.
