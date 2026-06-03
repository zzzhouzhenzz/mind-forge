{
  "topic": "short-term equity trading",
  "skeleton_summary": "Short-term equity trading spans intraday (scalping/day) to multi-day (swing) horizons on US-listed stocks, drawing on market microstructure, technical and quantitative signal research, execution tooling, disciplined risk sizing, and the regulatory rails (Reg NMS, FINRA 4210) that constrain retail and professional traders alike.",
  "topics": [
    {
      "name": "Market Microstructure & Mechanics",
      "description": "How quotes, trades, and liquidity providers actually form equity prices on the order book.",
      "subtopics": [
        {
          "name": "Microstructure Theory",
          "description": "Inventory, information, and game-theoretic models of dealer and order-driven markets.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.wiley.com/en-us/Market+Microstructure+Theory-p-x000428524",
              "title": "Market Microstructure Theory \u2014 Maureen O'Hara (Wiley)",
              "kind": "classic",
              "rationale": "The canonical textbook on microstructure theory; maps the whole intellectual tree from Kyle to sequential trade models."
            },
            {
              "url": "http://www.acsu.buffalo.edu/~keechung/MGF743/Readings/Hasbrouck's%20book.pdf",
              "title": "Empirical Market Microstructure \u2014 Joel Hasbrouck",
              "kind": "classic",
              "rationale": "Companion empirical reference that grounds theory in actual trade-and-quote data and VAR/impact estimation."
            },
            {
              "url": "https://www.lem.sssup.it/WPLem/files/1999-19.pdf",
              "title": "Market Microstructure: Theory and Empirics (LEM WP 1999-19)",
              "kind": "reference",
              "rationale": "A compact survey that links theoretical constructs to empirical regularities \u2014 good single-sitting primer."
            }
          ]
        },
        {
          "name": "Limit Order Book Dynamics",
          "description": "Queue priority, short-horizon price formation, and modeling of the continuous LOB.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://people.orie.cornell.edu/sfs33/LimitOrderBook.pdf",
              "title": "High-Frequency Trading in a Limit Order Book \u2014 Avellaneda & Stoikov",
              "kind": "paper",
              "rationale": "The standard market-making model; almost every LOB-level short-term trading paper cites it."
            },
            {
              "url": "https://www.tandfonline.com/doi/full/10.1080/14697688.2025.2522911",
              "title": "Deep Limit Order Book Forecasting: A Microstructural Guide (Quantitative Finance, 2025)",
              "kind": "recent",
              "rationale": "2025 survey-plus-benchmark of deep-learning LOB forecasting with open-source code \u2014 current state of the art for short-horizon prediction."
            },
            {
              "url": "https://arxiv.org/abs/2412.16850",
              "title": "A Limit Order Book Model for HFT with Rough Volatility (arXiv, 2024)",
              "kind": "recent",
              "rationale": "Recent theoretical LOB model incorporating rough volatility and Hawkes processes; useful for quants modeling intraday price formation."
            }
          ]
        },
        {
          "name": "Market Data & Depth of Book",
          "description": "What Level-1/Level-2/TotalView feeds actually contain and how to read them.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://databento.com/microstructure/level-2-market-data",
              "title": "What is Level-2 Market Data? \u2014 Databento Microstructure Guide",
              "kind": "reference",
              "rationale": "Clean vendor-agnostic explainer distinguishing MBP vs MBO and the mechanics of depth feeds."
            },
            {
              "url": "https://www.nasdaq.com/solutions/data/equities/nasdaq-totalview",
              "title": "Nasdaq TotalView \u2014 Full Depth of Book",
              "kind": "reference",
              "rationale": "The venue's own description of the flagship U.S. depth-of-book feed used by professional short-term traders."
            },
            {
              "url": "https://www.sec.gov/files/trading101basics.pdf",
              "title": "SEC OIEA \u2014 Trading Basics (Trading 101)",
              "kind": "reference",
              "rationale": "Plain-language primer on quotes, trades, and market participants from the SEC's investor education office."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Short-Term Trading Styles",
      "description": "The main retail/prop playbooks organized by holding period and catalyst.",
      "subtopics": [
        {
          "name": "Day Trading & Scalping",
          "description": "Intraday strategies that flatten by the close, including very-short-hold scalping.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.sec.gov/about/reports-publications/investorpubsdaytipshtm",
              "title": "SEC Investor Publication: Day Trading \u2014 Your Dollars at Risk",
              "kind": "reference",
              "rationale": "Official SEC framing of what day trading is and the risks new traders actually encounter \u2014 unusually candid."
            },
            {
              "url": "https://www.finra.org/investors/investing/investment-products/stocks/day-trading",
              "title": "FINRA \u2014 Day Trading (Investor Education)",
              "kind": "reference",
              "rationale": "Authoritative explanation of day-trading mechanics and the (historical) PDT designation from the regulator itself."
            },
            {
              "url": "https://www.sec.gov/news/studies/daytrading.htm",
              "title": "SEC Special Study: Report on Day-Trading Broker-Dealers",
              "kind": "classic",
              "rationale": "Early regulatory study of day-trading firms that shaped the current rulebook \u2014 foundational context."
            }
          ]
        },
        {
          "name": "Swing Trading",
          "description": "Multi-day to multi-week positioning targeting trend continuations and reversals.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.vectorvest.com/blog/swing-trading/swing-trading-patterns/",
              "title": "VectorVest \u2014 Chart Patterns for Swing Trading",
              "kind": "community",
              "rationale": "Practical pattern-by-pattern walkthrough of the setups swing traders actually use on daily charts."
            },
            {
              "url": "https://www.warriortrading.com/swing-trading-strategies/",
              "title": "Warrior Trading \u2014 Swing Trading Strategies for Beginners",
              "kind": "community",
              "rationale": "Widely-read retail practitioner guide covering entry/exit rules and watchlist mechanics."
            },
            {
              "url": "https://tradethatswing.com/how-to-swing-trade-continuation-patterns-in-stocks-and-which-ones-to-trade/",
              "title": "Trade That Swing \u2014 Continuation Patterns for Swing Trading",
              "kind": "community",
              "rationale": "Concrete criteria and examples for trading the most common continuation structures \u2014 actionable rules rather than vibes."
            }
          ]
        },
        {
          "name": "Event-Driven & Earnings",
          "description": "Short-term return patterns around announcements, especially post-earnings drift.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://en.wikipedia.org/wiki/Post%E2%80%93earnings-announcement_drift",
              "title": "Post-Earnings-Announcement Drift \u2014 Wikipedia",
              "kind": "reference",
              "rationale": "Clean entry point to the PEAD literature with references back to Ball & Brown (1968) and Bernard & Thomas."
            },
            {
              "url": "https://quantpedia.com/strategies/post-earnings-announcement-effect",
              "title": "Quantpedia \u2014 Post-Earnings Announcement Effect",
              "kind": "reference",
              "rationale": "Tradable-strategy framing with backtest parameters, performance, and linked academic papers."
            },
            {
              "url": "https://www.philadelphiafed.org/-/media/frbp/assets/working-papers/2021/wp21-07.pdf",
              "title": "PEAD.txt: Post-Earnings Announcement Drift Using Text (Philadelphia Fed WP, 2021)",
              "kind": "paper",
              "rationale": "Modern NLP-based extension showing PEAD still exists once you use text features from the earnings call \u2014 good bridge from classic anomaly to current practice."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Technical Analysis",
      "description": "The pattern/indicator/price-action toolkit most short-term traders learn first.",
      "subtopics": [
        {
          "name": "Classical Frameworks & Texts",
          "description": "The two textbooks that define the vocabulary of modern technical analysis.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.penguinrandomhouse.com/books/350647/technical-analysis-of-the-financial-markets-by-john-j-murphy/",
              "title": "Technical Analysis of the Financial Markets \u2014 John J. Murphy",
              "kind": "classic",
              "rationale": "The default reference: trends, patterns, indicators, intermarket analysis in one volume."
            },
            {
              "url": "https://www.amazon.com/Technical-Analysis-Explained-Fifth-Successful/dp/0071825177",
              "title": "Technical Analysis Explained, 5th Ed. \u2014 Martin J. Pring",
              "kind": "classic",
              "rationale": "Complementary to Murphy; stronger on sentiment, breadth, and cycle analysis used by swing traders."
            },
            {
              "url": "https://articles.stockcharts.com/article/a-tribute-to-john-murphy-1942-2026/",
              "title": "A Tribute to John Murphy (1942\u20132026) \u2014 StockCharts",
              "kind": "community",
              "rationale": "Useful contextual overview of Murphy's legacy and which parts of his framework are still canonical."
            }
          ]
        },
        {
          "name": "Candlestick Patterns",
          "description": "Statistical and visual reference for bar/candle formations and their edge.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://thepatternsite.com/CandleEntry.html",
              "title": "Bulkowski on Candlestick Patterns \u2014 ThePatternSite",
              "kind": "reference",
              "rationale": "Free pattern-by-pattern breakdown with bull/bear performance stats \u2014 rare for TA content."
            },
            {
              "url": "https://onlinelibrary.wiley.com/doi/book/10.1002/9781119202288",
              "title": "Encyclopedia of Candlestick Charts \u2014 Bulkowski (Wiley)",
              "kind": "classic",
              "rationale": "The statistically-grounded reference for 103 candlestick formations; the rigorous companion to Nison."
            },
            {
              "url": "https://thepatternsite.com/CandleVisual.html",
              "title": "Bulkowski Visual Candlestick Index",
              "kind": "reference",
              "rationale": "Visual lookup table \u2014 good for training pattern recognition on ambiguous real bars."
            }
          ]
        },
        {
          "name": "Classical Chart Patterns",
          "description": "Head-and-shoulders, triangles, flags, wedges \u2014 the structural patterns swing traders live on.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.wiley.com/en-us/Encyclopedia+of+Chart+Patterns,+3rd+Edition-p-9781119739685",
              "title": "Encyclopedia of Chart Patterns, 3rd Ed. \u2014 Bulkowski (Wiley, 2021)",
              "kind": "classic",
              "rationale": "Statistical bible of chart patterns; third edition has ~75 patterns with fresh samples and failure-rate analysis."
            },
            {
              "url": "https://traderlion.com/technical-analysis/swing-trading-patterns/",
              "title": "TraderLion \u2014 9 Best Swing Trading Patterns Every Trader Should Know",
              "kind": "community",
              "rationale": "Modern practitioner-focused distillation targeting short-term equity setups rather than generic TA."
            },
            {
              "url": "https://www.swing-trade-stocks.com/chart-patterns.html",
              "title": "Swing-Trade-Stocks \u2014 4 Profitable Chart Patterns for Swing Traders",
              "kind": "community",
              "rationale": "Tight, practical checklist of the handful of patterns that drive most real trades \u2014 useful filter over the long Bulkowski list."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Quantitative Short-Term Strategies",
      "description": "Research-grade short-horizon signals that have survived replication and transaction costs.",
      "subtopics": [
        {
          "name": "Momentum & Short-Term Reversal",
          "description": "The two most-studied short-horizon return anomalies in US equities.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.bauer.uh.edu/rsusmel/phd/jegadeesh-titman93.pdf",
              "title": "Returns to Buying Winners and Selling Losers \u2014 Jegadeesh & Titman (JoF 1993)",
              "kind": "classic",
              "rationale": "The original medium-term momentum paper; required reading before any short-horizon momentum work."
            },
            {
              "url": "https://link.springer.com/article/10.1007/s11408-022-00417-8",
              "title": "Momentum: What Do We Know 30 Years After Jegadeesh & Titman? (2022)",
              "kind": "recent",
              "rationale": "Modern replication-era review covering what still holds, cost-adjusted returns, and risk-based explanations."
            },
            {
              "url": "https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr513.pdf",
              "title": "Decomposing Short-Term Return Reversal \u2014 NY Fed Staff Report 513",
              "kind": "paper",
              "rationale": "Clean decomposition of the weekly/monthly reversal into liquidity-provision pay vs. true mispricing components."
            }
          ]
        },
        {
          "name": "Pairs Trading & Statistical Arbitrage",
          "description": "Relative-value trades across correlated/cointegrated equity pairs.",
          "subtopics": [],
          "sources": [
            {
              "url": "http://stat.wharton.upenn.edu/~steele/Courses/434/434Context/PairsTrading/PairsTradingGGR.pdf",
              "title": "Pairs Trading: Performance of a Relative-Value Arbitrage Rule \u2014 Gatev, Goetzmann, Rouwenhorst",
              "kind": "classic",
              "rationale": "The foundational empirical paper for distance-based pairs trading on US stocks, 1962\u20132002."
            },
            {
              "url": "https://academic.oup.com/rfs/article-abstract/19/3/797/1646694",
              "title": "Pairs Trading \u2014 RFS 2006 (published version)",
              "kind": "paper",
              "rationale": "Peer-reviewed version of the GGR results; cite-able anchor when writing up stat-arb research."
            },
            {
              "url": "http://stat.wharton.upenn.edu/~steele/Courses/434/434Context/PairsTrading/PairsTradingQFin05.pdf",
              "title": "Pairs Trading \u2014 Elliott, Van Der Hoek, Malcolm (Quantitative Finance 2005)",
              "kind": "paper",
              "rationale": "State-space/mean-reverting spread approach \u2014 the cointegration-flavored alternative to GGR's distance rule."
            }
          ]
        },
        {
          "name": "Building Algorithmic Strategies",
          "description": "Practitioner-facing books on actually implementing short-term quant strategies.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.wiley.com/en-us/Algorithmic+Trading:+Winning+Strategies+and+Their+Rationale-p-9781118460146",
              "title": "Algorithmic Trading: Winning Strategies and Their Rationale \u2014 Ernest Chan",
              "kind": "classic",
              "rationale": "Walks through mean-reversion, momentum, and event-driven strategies with code-level detail."
            },
            {
              "url": "https://www.wiley.com/en-us/Quantitative+Trading:+How+to+Build+Your+Own+Algorithmic+Trading+Business,+2nd+Edition-p-9781119800064",
              "title": "Quantitative Trading, 2nd Ed. \u2014 Ernest Chan",
              "kind": "classic",
              "rationale": "Second edition updates backtests with Python/R and adds ML regime-detection \u2014 good modern on-ramp."
            },
            {
              "url": "https://epchan.com/books",
              "title": "epchan.com \u2014 Author Page for Ernest Chan's Books",
              "kind": "reference",
              "rationale": "Errata, code, and supporting materials from the author \u2014 worth having alongside either book."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Execution & Market Access",
      "description": "How orders actually reach the market and how large/fast traders minimize cost.",
      "subtopics": [
        {
          "name": "Order Types",
          "description": "Market, limit, stop, stop-limit, and trailing \u2014 plus when each is dangerous.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.investor.gov/introduction-investing/investing-basics/how-stock-markets-work/types-orders",
              "title": "Investor.gov \u2014 Types of Orders",
              "kind": "reference",
              "rationale": "The SEC's plain-English reference; covers the core order types every retail short-term trader must know."
            },
            {
              "url": "https://www.sec.gov/oiea/investor-alerts-bulletins/ib_stoporders.html",
              "title": "SEC Investor Bulletin \u2014 Stop, Stop-Limit, and Trailing Stop Orders",
              "kind": "reference",
              "rationale": "Explains subtle behaviors of stop orders during volatile opens/closes \u2014 where most retail stops get hit badly."
            },
            {
              "url": "https://www.finra.org/investors/investing/investment-products/stocks/order-types",
              "title": "FINRA \u2014 Order Types",
              "kind": "reference",
              "rationale": "Complementary regulator-perspective overview that covers TIF qualifiers (day, GTC, IOC, FOK)."
            }
          ]
        },
        {
          "name": "Execution Algorithms (VWAP/TWAP/IS)",
          "description": "Scheduled and dynamic algorithms for working large orders without moving the tape.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.quantitativebrokers.com/blog/a-brief-history-of-implementation-shortfall",
              "title": "A Brief History of Implementation Shortfall \u2014 Quantitative Brokers",
              "kind": "reference",
              "rationale": "Industry overview of how Perold's IS framework became the dominant cost metric, and how algos are built to minimize it."
            },
            {
              "url": "https://arxiv.org/pdf/1408.6118",
              "title": "VWAP Execution as an Optimal Strategy \u2014 Frei & Westray (arXiv)",
              "kind": "paper",
              "rationale": "Shows formally when VWAP actually is optimal and when it isn't \u2014 important mental model for anyone using VWAP algos."
            },
            {
              "url": "https://medium.com/blockhouse/optimizing-your-trades-how-vwap-twap-and-other-models-can-improve-execution-00c99688f0b1",
              "title": "Optimizing Your Trades: VWAP, TWAP, and Other Models \u2014 Blockhouse",
              "kind": "community",
              "rationale": "Accessible side-by-side comparison of the scheduling algorithms used in production by agency brokers."
            }
          ]
        },
        {
          "name": "High-Frequency Trading & Market Making",
          "description": "The professional counterparty to most short-term retail flow.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.sec.gov/file/high-frequency-trading-market-structure",
              "title": "SEC \u2014 High-Frequency Trading Market Structure Resources",
              "kind": "reference",
              "rationale": "Regulator-curated landing page linking DERA working papers and policy notes on HFT."
            },
            {
              "url": "https://www.sec.gov/marketstructure/research/hft_lit_review_march_2014.pdf",
              "title": "SEC DERA \u2014 Equity Market Structure Literature Review Part II: HFT",
              "kind": "paper",
              "rationale": "Best single synthesis of the academic HFT literature; still the most-cited SEC staff paper on the topic."
            },
            {
              "url": "https://www.congress.gov/crs-product/R43608",
              "title": "CRS R43608 \u2014 High-Frequency Trading: Background, Concerns, Regulatory Developments",
              "kind": "reference",
              "rationale": "Congressional Research Service explainer \u2014 neutral, up-to-date policy context useful for practitioners."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Risk Management",
      "description": "Sizing trades, validating edges, and keeping drawdowns survivable.",
      "subtopics": [
        {
          "name": "Position Sizing & Kelly",
          "description": "Growth-optimal and fractional-Kelly sizing for trading edges.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://en.wikipedia.org/wiki/Kelly_criterion",
              "title": "Kelly Criterion \u2014 Wikipedia",
              "kind": "reference",
              "rationale": "Well-maintained entry point with formulas, fractional-Kelly, and links to Thorp's and MacLean/Ziemba's work."
            },
            {
              "url": "https://www.frontiersin.org/journals/applied-mathematics-and-statistics/articles/10.3389/fams.2020.577050/pdf",
              "title": "Practical Implementation of the Kelly Criterion (Frontiers, 2020)",
              "kind": "paper",
              "rationale": "Applies Kelly with realistic estimation error and constraints \u2014 closer to what a trader actually faces than textbook Kelly."
            },
            {
              "url": "https://arxiv.org/pdf/2508.16598",
              "title": "Sizing the Risk: Kelly, VIX, and Hybrid Approaches (arXiv, 2025)",
              "kind": "recent",
              "rationale": "Recent hybrid-Kelly sizing paper combining volatility signals with growth-optimal criteria \u2014 relevant for short-term traders in variable-vol regimes."
            }
          ]
        },
        {
          "name": "Backtesting & Overfitting",
          "description": "Why most discovered edges don't survive out-of-sample and how to measure that.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253",
              "title": "The Probability of Backtest Overfitting \u2014 Bailey, Borwein, L\u00f3pez de Prado, Zhu",
              "kind": "paper",
              "rationale": "Defines PBO and Deflated Sharpe Ratio \u2014 the tools for detecting selection bias in strategy research."
            },
            {
              "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2308659",
              "title": "Pseudo-Mathematics and Financial Charlatanism (AMS Notices)",
              "kind": "paper",
              "rationale": "Shows concretely how few trials it takes to manufacture a backtest with Sharpe > 1 under the null of no edge."
            },
            {
              "url": "https://www.sciencedirect.com/science/article/abs/pii/S0950705124011110",
              "title": "Backtest Overfitting in the Machine Learning Era (2024)",
              "kind": "recent",
              "rationale": "Modern comparison of out-of-sample methods (purged CV, combinatorial CV) on synthetic controlled data \u2014 current best practice."
            }
          ]
        },
        {
          "name": "Margin, Stops & Drawdown Controls",
          "description": "The rules and instruments that cap per-trade and per-account loss.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.sec.gov/files/daytrading.pdf",
              "title": "SEC \u2014 Margin Rules for Day Trading",
              "kind": "reference",
              "rationale": "Exactly what equity/buying-power rules apply to pattern day traders under FINRA 4210 \u2014 official summary."
            },
            {
              "url": "https://www.sec.gov/resources-investors/investor-alerts-bulletins/stop-stop-limits-trading-stop-orders",
              "title": "SEC Investor Bulletin \u2014 Stop, Stop-Limit, and Trailing Stop Orders",
              "kind": "reference",
              "rationale": "Explains the specific failure modes (gaps, halts, illiquid opens) that break naive stop-loss plans."
            },
            {
              "url": "https://www.fidelity.com/learning-center/trading-investing/trading/day-trading-margin",
              "title": "Fidelity \u2014 Day Trading Margin",
              "kind": "community",
              "rationale": "Broker-perspective walkthrough with real calculations of day-trading buying power \u2014 complements the regulator docs."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Trader Psychology & Behavioral Finance",
      "description": "Why traders systematically hurt their own returns and what the research says to do about it.",
      "subtopics": [
        {
          "name": "Trading Psychology (Practitioner)",
          "description": "Discipline, probabilistic thinking, and the mental game of execution.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.amazon.com/Trading-Zone-Confidence-Discipline-Attitude/dp/0735201447",
              "title": "Trading in the Zone \u2014 Mark Douglas",
              "kind": "classic",
              "rationale": "The most-cited trading-psychology book; frames trading as probabilistic pattern execution rather than prediction."
            },
            {
              "url": "https://www.goodreads.com/book/show/253516.Trading_in_the_Zone",
              "title": "Trading in the Zone \u2014 Goodreads overview",
              "kind": "reference",
              "rationale": "Useful to see the structure of arguments and reader reactions before committing to the full book."
            },
            {
              "url": "https://readingraphics.com/book-summary-trading-in-the-zone/",
              "title": "Book Summary \u2014 Trading in the Zone (ReadinGraphics)",
              "kind": "community",
              "rationale": "Concise summary of Douglas's core ideas for fast ingestion."
            }
          ]
        },
        {
          "name": "Retail Investor Performance",
          "description": "Empirical evidence on what happens when individuals trade actively.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=219228",
              "title": "Trading Is Hazardous to Your Wealth \u2014 Barber & Odean (SSRN)",
              "kind": "classic",
              "rationale": "Landmark evidence that most-active retail accounts underperform the market by ~650bps a year."
            },
            {
              "url": "https://faculty.haas.berkeley.edu/odean/papers%20current%20versions/individual_investor_performance_final.pdf",
              "title": "Trading Is Hazardous \u2014 final PDF (Haas/Berkeley)",
              "kind": "paper",
              "rationale": "Author-hosted final version of the paper with full methodology, tables, and household-level turnover data."
            },
            {
              "url": "https://onlinelibrary.wiley.com/doi/abs/10.1111/0022-1082.00226",
              "title": "Trading Is Hazardous \u2014 Journal of Finance (2000)",
              "kind": "paper",
              "rationale": "Canonical citation of record for the published version."
            }
          ]
        },
        {
          "name": "Loss Aversion & Cognitive Biases",
          "description": "The behavioral economics that underpins overtrading, disposition effect, and tilt.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://web.mit.edu/curhan/www/docs/Articles/15341_Readings/Behavioral_Decision_Theory/Kahneman_Tversky_1979_Prospect_theory.pdf",
              "title": "Prospect Theory: An Analysis of Decision under Risk \u2014 Kahneman & Tversky (1979)",
              "kind": "classic",
              "rationale": "The source paper for loss aversion, reference dependence, and probability weighting \u2014 all directly relevant to trader behavior."
            },
            {
              "url": "https://www.aeaweb.org/articles?id=10.1257%2Fjep.27.1.173",
              "title": "Thirty Years of Prospect Theory in Economics: A Review (JEP, 2013)",
              "kind": "paper",
              "rationale": "Barberis's review summarizing where prospect theory has held up empirically \u2014 including in finance applications."
            },
            {
              "url": "https://en.wikipedia.org/wiki/Prospect_theory",
              "title": "Prospect Theory \u2014 Wikipedia",
              "kind": "reference",
              "rationale": "Clean conceptual overview linking to the disposition effect and related trading-specific biases."
            }
          ]
        }
      ],
      "sources": []
    },
    {
      "name": "Regulation & Market Structure",
      "description": "The regulatory layer that shapes what short-term equity trading actually looks like in the US.",
      "subtopics": [
        {
          "name": "Regulation NMS",
          "description": "The 2005 rule set governing order protection, access, market data, and sub-penny pricing.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.sec.gov/rules-regulations/2005/06/regulation-nms",
              "title": "SEC \u2014 Regulation NMS (Official Page)",
              "kind": "reference",
              "rationale": "The regulator's own index of the Reg NMS rules and subsequent amendments."
            },
            {
              "url": "https://www.sec.gov/files/rules/final/34-51808.pdf",
              "title": "SEC Final Rule: Regulation NMS (Release 34-51808)",
              "kind": "classic",
              "rationale": "The adopting release \u2014 the authoritative text of Rules 610, 611, 612 and the market data rules."
            },
            {
              "url": "https://en.wikipedia.org/wiki/Regulation_NMS",
              "title": "Regulation NMS \u2014 Wikipedia",
              "kind": "reference",
              "rationale": "Useful plain-language orientation with pointers back into the primary documents."
            }
          ]
        },
        {
          "name": "Pattern Day Trader Rule & FINRA 4210",
          "description": "The margin regime that has defined retail short-term trading since 2001, now being overhauled.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://en.wikipedia.org/wiki/Pattern_day_trader",
              "title": "Pattern Day Trader \u2014 Wikipedia",
              "kind": "reference",
              "rationale": "Up-to-date summary of the PDT definition, $25k equity minimum, and 4\u00d7-maintenance buying power."
            },
            {
              "url": "https://www.federalregister.gov/documents/2026/01/14/2026-00519/self-regulatory-organizations-financial-industry-regulatory-authority-inc-notice-of-filing-of-a",
              "title": "Federal Register \u2014 FINRA Filing to Replace Day-Trading Margin with Intraday Margin (2026)",
              "kind": "recent",
              "rationale": "Primary source on the FINRA 4210 amendment eliminating the PDT designation \u2014 current regulatory state."
            },
            {
              "url": "https://www.finra.org/rules-guidance/notices/24-13",
              "title": "FINRA Regulatory Notice 24-13",
              "kind": "reference",
              "rationale": "FINRA's own notice setting up the rule change; essential for understanding what replaces PDT in practice."
            }
          ]
        },
        {
          "name": "HFT Policy & Meme-Stock Market Structure",
          "description": "The post-Flash-Crash and post-GameStop regulatory record on modern short-term market structure.",
          "subtopics": [],
          "sources": [
            {
              "url": "https://www.sec.gov/files/staff-report-equity-options-market-struction-conditions-early-2021.pdf",
              "title": "SEC Staff Report \u2014 Equity and Options Market Structure Conditions in Early 2021",
              "kind": "reference",
              "rationale": "The regulator's official post-mortem on the GameStop episode and its implications for retail short-term trading."
            },
            {
              "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4030179",
              "title": "Ad Hoc Academic Committee Report on Equity and Options Market Structure in Early 2021 (SSRN)",
              "kind": "paper",
              "rationale": "Academic counter-report (Mitts, Glosten, Brogaard, et al.) challenging key SEC conclusions on short and gamma squeezes."
            },
            {
              "url": "https://clsbluesky.law.columbia.edu/2022/02/22/an-academic-critique-of-the-secs-gamestop-report/",
              "title": "An Academic Critique of the SEC's GameStop Report (Columbia Blue Sky Blog)",
              "kind": "community",
              "rationale": "Readable summary of where the academic committee disagrees with the SEC \u2014 useful for forming an informed view quickly."
            }
          ]
        }
      ],
      "sources": []
    }
  ],
  "notes": "Scope is US cash equities; options-specific mechanics are referenced only where they feed equity price dynamics (e.g., gamma/meme events). Futures and FX short-term trading are excluded. Classic academic anchors (Jegadeesh-Titman, Gatev et al., Almgren-Chriss, Barber-Odean, Kahneman-Tversky) are mixed with recent (2024-2026) LOB/ML execution papers and current regulatory materials (FINRA 4210 filing, 2026 PDT change). Some subtopics intentionally favor official SEC/FINRA sources over commercial blogs."
}