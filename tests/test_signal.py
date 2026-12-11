import pandas as pd
import pytest

from optopsy_assetfeed import assetfeed_attention_spike, csv_provider, register


def make_series(values, start="2026-01-01"):
    dates = pd.date_range(start, periods=len(values), freq="D")
    return pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "value": values})


def make_prices(symbol, start, periods):
    dates = pd.date_range(start, periods=periods, freq="D")
    return pd.DataFrame(
        {"underlying_symbol": symbol, "quote_date": dates, "close": 100.0}
    )


def test_flags_only_the_spike_day():
    series = make_series([50] * 25 + [140] + [50] * 4)
    sig = assetfeed_attention_spike(provider=lambda c, i, d: series)
    data = make_prices("AAPL", "2026-01-01", 30)
    flagged = data.loc[sig(data), "quote_date"].dt.strftime("%Y-%m-%d").tolist()
    assert flagged == ["2026-01-26"]


def test_spike_does_not_raise_its_own_baseline():
    series = make_series([50] * 20 + [100])
    sig = assetfeed_attention_spike(provider=lambda c, i, d: series)
    data = make_prices("AAPL", "2026-01-01", 21)
    assert sig(data).iloc[-1]


def test_quiet_ticker_below_min_mentions_is_ignored():
    series = make_series([2] * 25 + [9] + [2] * 4)
    sig = assetfeed_attention_spike(provider=lambda c, i, d: series)
    data = make_prices("TINY", "2026-01-01", 30)
    assert not sig(data).any()


def test_missing_values_do_not_break_and_are_not_spikes():
    values = [50] * 10 + [None] + [50] * 14 + [160]
    sig = assetfeed_attention_spike(
        lookback=5, provider=lambda c, i, d: make_series(values)
    )
    data = make_prices("AAPL", "2026-01-01", 26)
    assert sig(data).iloc[-1]
    assert not sig(data).iloc[10]


def test_each_symbol_uses_its_own_series_and_one_request():
    calls = []

    def provider(asset_class, identifier, days):
        calls.append(identifier)
        spike = [50] * 25 + [150] + [50] * 4
        flat = [50] * 30
        return make_series(spike if identifier == "AAPL" else flat)

    sig = assetfeed_attention_spike(provider=provider)
    data = pd.concat(
        [make_prices("AAPL", "2026-01-01", 30), make_prices("MSFT", "2026-01-01", 30)],
        ignore_index=True,
    )
    mask = sig(data)
    assert data.loc[mask, "underlying_symbol"].unique().tolist() == ["AAPL"]
    sig(data)
    assert sorted(calls) == ["AAPL", "MSFT"]


def test_dates_outside_the_series_are_false_and_empty_series_is_safe():
    sig = assetfeed_attention_spike(provider=lambda c, i, d: pd.DataFrame(columns=["date", "value"]))
    data = make_prices("AAPL", "2026-01-01", 5)
    assert not sig(data).any()


def test_bad_parameters_are_rejected():
    with pytest.raises(ValueError):
        assetfeed_attention_spike(threshold=0, provider=lambda *a: None)


def test_csv_provider_replays_file(tmp_path):
    rows = make_series([50] * 25 + [140] + [50] * 4)
    rows.insert(0, "symbol", "AAPL")
    path = tmp_path / "mentions.csv"
    rows.to_csv(path, index=False)
    sig = assetfeed_attention_spike(provider=csv_provider(str(path)))
    data = make_prices("AAPL", "2026-01-01", 30)
    assert sig(data).sum() == 1


def test_register_shape_and_defaults():
    registry = register()
    assert set(registry) == {"assetfeed_attention_spike"}
    assert callable(registry["assetfeed_attention_spike"])


def test_works_with_optopsy_signal_dates():
    from optopsy.signals import signal_dates

    series = make_series([50] * 25 + [140] + [50] * 4)
    sig = assetfeed_attention_spike(provider=lambda c, i, d: series)
    result = signal_dates(make_prices("AAPL", "2026-01-01", 30), sig)
    assert len(result) == 1
    assert result["underlying_symbol"].iloc[0] == "AAPL"


def test_optopsy_discovers_the_plugin_through_entry_points():
    from optopsy.plugins import get_plugin_signals

    assert "assetfeed_attention_spike" in get_plugin_signals()
