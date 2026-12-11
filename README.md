# optopsy-assetfeed

A small signal plugin for [Optopsy](https://github.com/goldspanlabs/optopsy). It marks the days when a stock is discussed far more than usual, using daily mention counts from the AssetFeed API. Use it as an entry or exit filter next to the built-in signals.

## Install

    pip install git+https://github.com/assetfeed/optopsy-assetfeed

Optopsy finds it through the `optopsy.signals` entry point, so the signal shows up as `assetfeed_attention_spike`.

You need an AssetFeed API key, free at https://assetfeed.com/market-data/api . Put it in `ASSETFEED_API_KEY`.

## Use

    import optopsy as op
    from optopsy.signals import signal_dates
    from optopsy_assetfeed import assetfeed_attention_spike

    stocks = op.load_cached_stocks("AAPL")
    entry = signal_dates(stocks, assetfeed_attention_spike(threshold=2.0, lookback=20))
    results = op.long_calls(options, entry_dates=entry)

A day is flagged when its mentions are at least `threshold` times the average of the previous `lookback` days, and at least `min_mentions`. The day itself is not part of its own average.

## Things to know

- The numbers are daily, one value per UTC day, so this is a daily filter.
- History goes back up to 365 days (`days` can be 7, 30, 90 or 365).
- A day with too few posts has no value and is never flagged.
- Free keys have a monthly credit limit. Each symbol is requested once per signal object and cached.
- To replay without the network, use `csv_provider("mentions.csv")` (columns `symbol,date,value`) as the `provider`.
- It describes how much people talk, not where the price goes. It is a filter, not advice.

## Tests

    pip install -e .[test] optopsy
    pytest
