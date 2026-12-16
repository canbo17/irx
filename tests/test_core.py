# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Core checks: radiometry, scene truth, sensor, detectors, segmentation, metrics, service."""

import numpy as np
import pytest

from irx import presets, service
from irx.core import radiometry as rad
from irx.core.scene import SceneConfig, render
from irx.core.sensor import DegradeConfig, degrade, motion_kernel
from irx.detect import enhance as en
from irx.detect import threshold as th
from irx.detect.components import components
from irx.segment.methods import gmm1d, kmeans1d


def test_band_radiance_monotonic_and_inverse():
    t = np.array([250.0, 290.0, 350.0, 700.0])
    lt = rad.band_radiance(t, "lwir")
    assert np.all(np.diff(lt) > 0)
    assert np.allclose(rad.temperature_of(lt, "lwir"), t, atol=0.6)
    # LWIR 8-12 um at 300 K: ~26 % of sigma T^4 / pi = 146 W m^-2 sr^-1 -> ~38; dL/dT ~ 0.6
    assert 35.0 < float(rad.band_radiance(300.0, "lwir")) < 42.0
    assert 0.4 < rad.d_radiance_dt(300.0, "lwir") < 0.8


def test_beer_law_matches_paper_order():
    g = rad.attenuation_per_km(23.0, 50.0, "lwir")
    tau = float(rad.transmittance(1200.0, g))
    assert 0.7 < tau < 0.85  # Kim et al. 2014 Fig. 6: 0.76 at 1.2 km


def test_scene_is_deterministic_and_truth_centroid():
    cfg = SceneConfig.from_dict({"background": "sky", "cloud_cover": 0.0, "seed": 3,
                                 "targets": [{"kind": "hotspot", "x": 100.3, "y": 80.6, "range_m": 200}]})
    a, b = render(cfg), render(cfg)
    assert np.array_equal(a.radiance, b.radiance)
    t = a.truth[0][0]
    assert abs(t.x - 100.3) < 0.15 and abs(t.y - 80.6) < 0.15
    assert a.masks[0][round(t.y), round(t.x)] == 1


def test_subpixel_target_area_scales_with_range():
    def area(r):
        c = SceneConfig.from_dict({"targets": [{"kind": "hotspot", "x": 50, "y": 50, "range_m": r}]})
        return render(c).truth[0][0].area_px
    # area ~ 1/R^2
    assert area(1000) == pytest.approx(area(2000) * 4, rel=0.15)


def test_sensor_noise_level_and_kernel_sum():
    c = SceneConfig.from_dict({"cloud_cover": 0.0, "frames": 2})
    s = render(c)
    d = degrade(s.radiance, c.sensor(), DegradeConfig(netd_mk=100, fpn_gain_pct=0, fpn_offset_k=0, column_k=0,
                                                      bad_pixel_pct=0, psf="none"))
    diff = (d.counts[1] - d.counts[0])[:40, :]
    assert np.std(diff) / np.sqrt(2) == pytest.approx(d.noise_counts, rel=0.1)
    assert motion_kernel(7.0, 30.0).sum() == pytest.approx(1.0)


def test_otsu_and_kittler_split_bimodal():
    rng = np.random.default_rng(0)
    x = np.concatenate([rng.normal(0, 1, 5000), rng.normal(10, 1, 5000)])
    assert 3 < th.otsu(x) < 7
    assert 3 < th.kittler(x) < 7


def test_otsu_matches_skimage():
    sk = pytest.importorskip("skimage.filters")
    rng = np.random.default_rng(1)
    x = np.concatenate([rng.normal(2, 1, 3000), rng.normal(7, 1.5, 2000)])
    assert th.otsu(x) == pytest.approx(sk.threshold_otsu(x, nbins=256), abs=0.15)


def test_cfar_flags_point_in_noise():
    rng = np.random.default_rng(2)
    img = rng.normal(0, 1, (64, 64))
    img[32, 32] += 12
    for v in ("ca", "go", "so", "os"):
        b = img > th.cfar(img, v, 15, 5, 1e-5)
        assert b[32, 32]
        assert b.sum() < 6


def test_tcf_finds_moving_point():
    rng = np.random.default_rng(3)
    f = rng.normal(100, 1, (6, 48, 48))
    for k in range(6):
        f[k, 24, 10 + 3 * k] += 15
    t = en.tcf(f, 5, 5, pre_sigma=0)
    assert np.unravel_index(np.argmax(t), t.shape) == (24, 25)


def test_kmeans_and_gmm_two_groups():
    rng = np.random.default_rng(4)
    v = np.concatenate([rng.normal(0, 1, 400), rng.normal(20, 1, 100)])
    lab, cen = kmeans1d(v, 2, rng)
    assert cen[0] == pytest.approx(0, abs=0.3) and cen[1] == pytest.approx(20, abs=0.3)
    assert lab[400:].mean() == 1.0
    resp, mu = gmm1d(v, 2, rng)
    assert mu[1] == pytest.approx(20, abs=0.3)
    assert (resp[400:, 1] > 0.5).all()


def test_components_centroid():
    s = np.zeros((20, 20))
    s[5:8, 10:13] = 5
    d, _lab = components(s > 1, s)
    assert len(d) == 1 and d[0].x == pytest.approx(11) and d[0].y == pytest.approx(6) and d[0].area == 9


@pytest.mark.parametrize("sid", list(presets.SCENARIOS))
def test_every_scenario_runs(sid):
    r = service.run(presets.scenario_config(sid))
    assert r["meta"]["timing_ms"]["total"] < 5000
    assert r["eval"]["has_truth"]


def test_paper_tcf_case_detects_both_missiles():
    r = service.run(presets.scenario_config("irst_missile"))
    d = r["eval"]["detection"]
    assert d["pd"] == 1.0 and d["fp"] <= 5 and d["pe_px"] < 1.0


def test_both_polarity_finds_cold_target_with_one_sided_filter():
    # top-hat only responds to bright structures: "both" must also run it on the negated image
    rng = np.random.default_rng(5)
    img = rng.normal(1000, 2, (80, 80))
    img[30:40, 30:36] -= 60  # a cold blob
    c = en.enhance("tophat", img[None], 0, {"radius": 8})
    both = np.maximum(c, en.enhance("tophat", -img[None], 0, {"radius": 8}))
    assert both[35, 33] > 40 > c[35, 33]


def test_segmentation_grows_beyond_small_detection():
    from irx.detect.components import Detection
    from irx.segment.methods import segment
    img = np.zeros((120, 120))
    img[30:90, 50:62] = 10.0  # a tall target; the detection covers only its top
    img[30:36, 54:58] = 14.0
    lab = np.zeros(img.shape, np.int32)
    lab[30:36, 54:58] = 1
    d = Detection(id=1, x=55.5, y=32.5, area=24, bbox=(54, 30, 57, 35), peak=14.0, px=55, py=32)
    m = segment(img, [d], lab, {"method": "grow", "frac": 0.3, "pad": 4}) == 1
    assert m.sum() >= 0.9 * 60 * 12


def test_sam_extended_target_and_point_fallback():
    from irx.presets import _merge
    from irx.segment import sam
    if not sam.available():
        pytest.skip("SAM model not downloaded / onnxruntime missing")
    c = presets.scenario_config("auto_day")
    c["eval"]["roc"] = False
    base = service.run(c)["eval"]["segmentation"]["post"]["mean_iou"]
    r = service.run(_merge(c, {"segment": {"method": "sam", "sam_coarse": "gmm"}}))
    assert r["eval"]["segmentation"]["post"]["mean_iou"] >= base  # SAM helps extended targets
    c = presets.scenario_config("ground_heater")
    r = service.run(_merge(c, {"segment": {"method": "sam", "sam_coarse": "kmeans"}}))
    assert r["eval"]["segmentation"]["post"]["mean_iou"] > 0.9  # point targets keep the classical mask
