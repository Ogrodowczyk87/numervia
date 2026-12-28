# GOV.UK news images

Cards now use lead-image URLs from GOV.UK Content API, not Pexels illustrations. No stock photos remain bundled. Many government reports have no lead image, so those cards retain the image-unavailable placeholder.

The worker checks at most the first three eligible articles per feed, sequentially, with a two-second HTTP timeout and a 1 MiB metadata limit. Only HTTPS raster-image URLs on `assets.publishing.service.gov.uk/media/` are accepted. Separately captioned/credited images are skipped pending clarification of their reuse terms. No article HTML is scraped or rendered. GOV.UK's default OGL terms apply except where stated otherwise; this is not a blanket grant for third-party photographs.

Each Content API lookup needs a durable reservation in the same GOV.UK ledger before HTTP. The protective budget is now 40 total feed/metadata requests per rolling 24 hours, warning at 32. Normal maximum is 8 feed reads plus 24 metadata reads per day. This is Numervia's self-imposed cap, not a promised GOV.UK quota. Failed requests count; existing history is preserved. Metadata failures keep the headlines, with no automatic HTTP retries or redirects.

Only image URLs are saved in the existing snapshots. The browser loads pictures directly from the official asset host using lazy loading and no referrer. Ordinary browser image requests are separate from backend metadata requests. Public news API requests still only read cache and do not fetch GOV.UK metadata. Missing/broken images retain the placeholder.

Sources checked 28 December 2026: [GOV.UK Content API](https://content-api.publishing.service.gov.uk/), [GOV.UK terms](https://www.gov.uk/help/terms-conditions), [image copyright guidance](https://guidance.publishing.service.gov.uk/formatting-content/images/).

The local saved preview was enriched explicitly once. Subsequent scheduled refreshes use the same helper after the Lambda package has been rebuilt and deployment approved. No AWS deployment was performed.
