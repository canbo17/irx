# Python environment of this project

One source of truth: `../environment.yml`. Exact build list: `irx.lock.txt` (created at first setup).
The web front end is pinned by `frontend/package-lock.json`. Node.js comes from the system
(same as InSAR Studio).

## First setup (once)

```
cd ~/05_projects/04_IRimageProc
conda env create -f environment.yml
conda activate irx
python -c "import numpy, scipy, fastapi; print('ok')"
conda list -n irx --explicit > envs/irx.lock.txt
```
Then replace every `>=` line in `environment.yml` with the installed version (`conda list -n irx
<name>`), so the file is fully pinned. Once `pyproject.toml` exists: `pip install -e . --no-deps`.

## Adding a library

1. Add it to `../environment.yml` with its version and a short comment on why.
2. `conda install -n irx -c conda-forge name=1.2.3`
3. `conda run -n irx python -m pytest -q`
4. `conda list -n irx --explicit > envs/irx.lock.txt`
5. Commit `environment.yml` and the lock file together.
Anything used by `irx/core` must also exist in Pyodide (check first).

## Re-creating the env exactly

```
conda create -n irx --file envs/irx.lock.txt   # same platform (macOS arm64)
```
Other platforms: `conda env create -f environment.yml`.

## Never

- install into `base`;
- `pip install` a library into the env (pip only for `pip install -e .`);
- upgrade a library without changing its pin in `environment.yml`.

## Release build environment (desktop app)

| environment | where | used for | defined by | exact lock |
|---|---|---|---|---|
| `irx-build` | `envs/irx-build/` (not in git) | release builds only (`tools/build_release.py`, `tools/make_macos_app.py`) | clone of `irx` + `build.yml` | `irx-build.lock.txt` |

```
rm -rf envs/irx-build
conda create -p envs/irx-build --clone irx
conda install -p envs/irx-build -c conda-forge nuitka ordered-set zstandard
conda list -p envs/irx-build --explicit > envs/irx-build.lock.txt
```
Re-create it after any change to the `irx` env.
