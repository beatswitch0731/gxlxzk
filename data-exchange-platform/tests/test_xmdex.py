# -*- coding: utf-8 -*-
"""Manual compatibility probe for the historical Xiamen scraper."""

import sys

sys.path.insert(0, r"E:\1work\data-exchange-platform")


def main():
    try:
        import scraper.xiamen
        scraper = scraper.xiamen.XiamenScraper(":memory:")
        print("XiamenScraper created:", scraper.exchange_id, scraper.name, scraper.base_url)
    except Exception as exc:
        print("ERROR:", type(exc).__name__, str(exc))


if __name__ == "__main__":
    main()
