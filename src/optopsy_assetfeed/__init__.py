"""Optopsy signal plugin backed by AssetFeed daily mention counts."""

from ._signal import MentionsProvider, assetfeed_attention_spike, rest_provider, csv_provider

__all__ = [
    "MentionsProvider",
    "assetfeed_attention_spike",
    "csv_provider",
    "register",
    "rest_provider",
]


def register() -> dict:
    """Entry point for the ``optopsy.signals`` group.

    Returns ``{name: factory}``, the shape optopsy expects from plugins.
    """
    return {
        "assetfeed_attention_spike": lambda **kw: assetfeed_attention_spike(
            threshold=kw.get("threshold", 2.0),
            lookback=kw.get("lookback", 20),
            min_mentions=kw.get("min_mentions", 20),
            days=kw.get("days", 365),
            asset_class=kw.get("asset_class", "stock"),
        )
    }
