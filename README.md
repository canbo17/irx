# irExploitTool by CALE

**Infrared target detection and segmentation, scored against exact truth.**

Live demo: **https://infrared.calefamily.org**

Build a synthetic thermal scene with known targets, pass it through a sensor model, then find the targets again. Because the scene is generated, the true position and outline of every target are known, so each processing step can be measured. You can also upload your own thermal image and run the same chain on it.

## Pipeline

| Step | What happens |
|---|---|
| **1. Scene** | Sky, sea, city, road or terrain background with targets such as aircraft, drones, boats, people and cars |
| **2. Sensor** | Optics blur, motion smear, jitter, detector noise (NETD), fixed-pattern noise, stripes and bad pixels |
| **3. Pre-process** | Bad-pixel repair, destriping, spatial and frequency filters, de-smearing |
| **4. Detect** | Background suppression, signal-to-clutter maps, thresholding and temporal filters |
| **5. Segment** | Outline each target, then clean up the mask |
| **6. Evaluate** | Detection rate, false alarms, position error, ROC, clutter-suppression gain and IoU |

Eight preset scenarios cover missile search and track, air defense, counter-drone, maritime, automotive (night and day), drone overwatch and ground surveillance. A built-in Guide explains the methods and cites the sources.

## Methods

- **Radiometry:** in-band Planck radiance (LWIR, MWIR, SWIR) with Beer's law atmospheric attenuation.
- **Detection:** the starting point is [Kim, Sun and Kim (2014)](https://doi.org/10.1155/2014/140930), including its temporal contrast filter. Other options include top-hat, max-median and local contrast filters, with Otsu, Kittler-Illingworth, CFAR and hysteresis thresholds.
- **Segmentation:** Otsu, K-means, Gaussian mixtures and region growing, implemented in NumPy and SciPy.
- **Segment Anything:** optional MobileSAM segmentation when run locally or as a desktop app. It is not available on the website.
- **De-smearing:** Richardson-Lucy and Wiener deconvolution.

## Tech stack

Python, NumPy and SciPy for the processing, FastAPI for the API, and React, TypeScript, Vite and Plotly for the interface. Hosted on Vercel.

```
irx/core/        radiometry, scenes, textures and sensor model
irx/process/     pre- and post-processing
irx/detect/      enhancement, thresholds and connected components
irx/segment/     classical segmentation and MobileSAM
irx/metrics.py   scoring against truth
irx/api/         FastAPI app
frontend/        React + TypeScript interface
api/index.py     Vercel function entry point
tools/           macOS desktop app build
tests/           pytest suite
```

## Development setup

Requires conda and Node.js. Use of the code is subject to the [license](#license) below.

```bash
conda env create -f environment.yml
conda activate irx
pip install -e . --no-deps

cd frontend && npm ci && npm run build && cd ..
irx serve                        # http://127.0.0.1:8795
```

Run one scenario from the command line, or the tests:

```bash
irx run --scenario air_defense
python -m pytest -q
```

## Built with Claude Code

I built this tool working with [Claude Code](https://claude.com/product/claude-code), Anthropic's agentic coding tool.

## Limitations

This is a research and teaching tool. Scenes, targets, sensors and atmosphere are simplified models with illustrative numbers, and do not describe any real system. The methods come from openly published literature. The presets are tuned on their default scenes, so other random seeds can give more missed targets and false alarms. The output is not for operational use.

## License

© 2026 Ali Can Bakir. All rights reserved. The source is public to view, but it is **not open source**: no permission is granted to use, copy, modify or distribute it without prior written permission. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Contact and other projects: [alicanbakir.calefamily.org](https://alicanbakir.calefamily.org)
