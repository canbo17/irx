# Third-party methods and software

© 2026 Ali Can Bakir. All rights reserved. The Software itself is proprietary (see `LICENSE`).
It relies on the following third-party works, each under its own terms.

## Methods (implemented natively; no third-party code copied)

Full list with DOIs: `skills.md` Section 10 and the Guide's "References and credits". Main sources:
Kim, Sun, Kim (2014) doi:10.1155/2014/140930 (CC BY); Otsu (1979); Kittler & Illingworth (1986);
Rohling (1983); Deshpande et al. (1999); Bai & Zhou (2010); Chen et al. (2014); Silverman et al. (1998);
Lloyd (1982); Dempster, Laird & Rubin (1977); Richardson (1972) / Lucy (1974).

## Shared code

`irx/vendor/psfest/` is copied from psfEstimationTool by CALE (same owner, same proprietary licence).

## Software (runtime and build; used as libraries, not modified)

| Component | Licence |
|---|---|
| Python | PSF License |
| NumPy | BSD-3-Clause |
| SciPy | BSD-3-Clause |
| ONNX Runtime (desktop / local only) | MIT |
| Pillow | MIT-CMU (HPND) |
| scikit-image (tests only) | BSD-3-Clause |
| FastAPI, Starlette | MIT, BSD-3-Clause |
| Uvicorn | BSD-3-Clause |
| pydantic | MIT |
| React, React DOM | MIT |
| Vite | MIT |
| TypeScript | Apache-2.0 |
| plotly.js | MIT |
| lucide-react | ISC |

## Data

All scenes are generated; no third-party imagery is shipped. The paper PDF in `references/` is
open access (CC BY) and is not redistributed (gitignored).

## Models (downloaded on request, not shipped)

| Model | Source | Licence |
|---|---|---|
| MobileSAM image encoder + SAM mask decoder (ONNX) | huggingface.co/Acly/MobileSAM, revision 0d3b4033, from MobileSAM (C. Zhang et al. 2023) and Segment Anything (Meta AI, Kirillov et al. 2023) | ONNX export MIT; MobileSAM weights Apache-2.0; SAM Apache-2.0 |
