# Sample data

`0802.sdr` is one METEK PCS.2000-64 product-layer sample file.

## Usage and data-use notice

The sample is included solely for testing and demonstrating the sodarx
software. It may not be redistributed, republished, or used for any purpose
other than testing this software. The sample is not covered by the MIT license
that applies to the source code. See `DATA_LICENSE.txt` for the full notice.

Run the parser with:

```bash
PYTHONPATH=src python -m sodarx.cli parse examples/data/0802.sdr
```
