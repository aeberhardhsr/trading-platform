"""Explicitly opt-in TESTNET only. No order placement."""

import argparse
from pathlib import Path

from app.integrations.broker import Binance
from app.integrations.market import filters


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved-testnet-keys", type=Path, required=True)
    parser.add_argument("--symbol", required=True)
    args = parser.parse_args()
    root = args.approved_testnet_keys
    key = (root / "testnet-api").read_text().strip()
    private = (root / "testnet-private").read_text().strip()
    b = Binance("TESTNET", key, private)
    data = filters(b.metadata(args.symbol)["symbols"][0])
    assert b.clock() > 0 and isinstance(b.balances(), list) and isinstance(b.opened(), list)
    print("TESTNET Lesetest", args.symbol, data["status"], data["types"])


if __name__ == "__main__":
    main()
