/** Plain-English meanings for every trading term the app shows. One place, so the
 *  same word is always explained the same way. Shown by <InfoTip>. */
export const GLOSSARY = {
  accountValue:
    'Everything the account is worth right now: cash plus the current value of all shares held. Brokers call this "equity".',
  todayPl:
    "Profit or loss since yesterday's close. P&L means profit and loss. Green is a gain, red is a loss.",
  totalPl: 'Profit or loss since the account started (its first recorded value).',
  buyingPower:
    'What Alpaca would let you spend, including borrowed money (margin). This app never borrows: it only spends cash.',
  cash: 'Money in the account not invested in any stock.',
  invested: 'The current value of all shares you hold.',
  investedPct: 'How much of the account is in stocks rather than cash.',
  market: 'US stock market hours: 9:30 AM to 4:00 PM New York time, on weekdays.',
  shares: 'Number of shares.',
  avgCost: 'The average price you paid per share.',
  price: 'The latest price per share.',
  marketValue: 'Shares × latest price: what the holding is worth now.',
  dayGain: "Gain or loss on this holding since yesterday's close.",
  totalGain: 'Gain or loss on this holding since you bought it.',
  orderType:
    'Market: buy or sell right away at the current price. Stop: a standing order that sells automatically if the price falls to a set level.',
  filled: 'How many shares actually traded.',
  fillPrice: 'The average price the shares traded at.',
  rsi: 'RSI (Relative Strength Index) is a 0 to 100 score of recent price moves. Above 70 means it has risen fast and may be stretched; below 30 means it has fallen fast. The strategy buys dips when RSI is low.',
  sma: 'A moving average is the average closing price over the last N days. It smooths out daily noise to show the trend.',
  sma50:
    'Average closing price over the last 50 trading days (about 2½ months): the medium-term trend.',
  sma200:
    'Average closing price over the last 200 trading days (about 10 months): the long-term trend.',
  trend:
    'Whether the price is above its 200-day average. Above usually means a long-term uptrend; the strategy only buys stocks in an uptrend.',
  macd: 'MACD measures momentum by comparing a short and a long average. "Strengthening" means upward momentum is building; "Weakening" means it is fading.',
  atr: 'ATR (Average True Range) is how much the price typically moves in a day, in dollars, over the last 14 days. Stops are set a multiple of ATR below the buy price, so jumpy stocks get more room.',
  stopLoss:
    'A sell order placed right after buying. If the price falls to this level, the shares are sold automatically to limit the loss.',
  changePct: "Price change since the previous day's close.",
  riskPerTrade:
    'How much of the account you would lose if a trade hits its stop-loss. Share counts are sized to match.',
  decisionStatus:
    'Pending: waiting for the market to open. Submitted: sent to Alpaca. Rejected: a risk limit blocked it. Skipped: no longer valid. Expired: too old to trade.',
  signalDate:
    'The trading day whose closing prices triggered the signal. Orders go out after the next open.',
  totalReturn: 'Gain or loss over the whole period, as a percentage of starting cash.',
  cagr: 'Average yearly return, compounded (CAGR). Lets periods of different length be compared.',
  drawdown:
    'The largest drop from a high point to a later low. Shows the worst losing stretch you would have had to sit through.',
  sharpe:
    'Return compared with how bumpy the ride was (Sharpe ratio). Above 1 is good, below 0.5 is weak.',
  winRate: 'Share of finished trades that made money.',
  profitFactor:
    'Total money made on winning trades divided by total lost on losing ones. Above 1 means the winners outweighed the losers.',
  timeInvested: 'Share of days the strategy held at least one position.',
  benchmark:
    'SPY tracks the S&P 500. Buying it and holding is the simple alternative every strategy should beat.',
  slippage:
    'The small extra cost of trading because you rarely get the exact quoted price. Measured in basis points: 1 bp = 0.01%, so 5 bps = 0.05% per trade.',
  commission:
    'A broker fee per share. Alpaca charges none on US stocks; add one to be conservative.',
  splits:
    'Train: the period you tune on. Validation: a check on unseen data. Out-of-sample: the final test. If results only look good in Train, the strategy is probably fitted to luck.',
  killSwitch:
    'An emergency stop. While on, no strategy can place new buys. Stop-losses stay in place unless you also choose to sell everything.',
  paper:
    'Paper trading uses simulated money in an Alpaca practice account. No real money is ever at risk.',
} as const

export type GlossaryKey = keyof typeof GLOSSARY
