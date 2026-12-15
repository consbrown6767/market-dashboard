"""Tests for backfill_history.py, using made-up candles."""

import unittest

from backfill_history import candle_quote, daily_points, empty_venues, hourly_rows, polymarket_points

CANDLE = {"end_period_ts": 1793854800, "yes_bid": {"close_dollars": "0.2100"}, "yes_ask": {"close_dollars": "0.2200"}}
EMPTY = {"end_period_ts": 1793858400, "yes_bid": {}, "yes_ask": {"close_dollars": "0.2200"}}
MARKET = {"event": "KXPRESPERSON-28", "ticker": "T", "label": "Jon Ossoff"}


class CandleTests(unittest.TestCase):
    def test_reads_closing_quotes(self):
        self.assertEqual(candle_quote(CANDLE), (0.21, 0.22))

    def test_an_empty_side_gives_nothing(self):
        self.assertEqual(candle_quote(EMPTY), (None, None))

    def test_hourly_rows_match_the_live_format_and_skip_empty_hours(self):
        rows = hourly_rows(MARKET, [CANDLE, EMPTY])
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0]), {"fetched_at", "event_ticker", "ticker", "label", "yes_bid", "yes_ask"})

    def test_daily_points_use_the_midpoint(self):
        self.assertEqual(list(daily_points([CANDLE]).values()), [0.215])

    def test_polymarket_keeps_the_first_price_of_each_utc_day(self):
        rows = [{"timestamp": 1770897600, "price": 0.025}, {"timestamp": 1770854400, "price": 0.024},
                {"timestamp": 1770940800, "price": 0.0255}]
        self.assertEqual(polymarket_points(rows), {"2026-02-12": 0.024, "2026-02-13": 0.0255})

    def test_a_venue_with_no_prices_at_all_is_caught(self):
        kalshi_only = {"winner": {"a": {"kalshi": {"2026-01-01": 0.2}, "polymarket": {}}}}
        self.assertEqual(empty_venues(kalshi_only), ["polymarket"])
        kalshi_only["winner"]["b"] = {"polymarket": {"2026-01-01": 0.1}}
        self.assertEqual(empty_venues(kalshi_only), [])


if __name__ == "__main__":
    unittest.main()
