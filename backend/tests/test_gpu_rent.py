"""GPU rent parser. No network."""
import gpu_rent


def test_parse_range_drops_non_finite():
    body = {"data": {"result": [{"values": [
        [1_700_000_000, "3.25"],
        [1_700_086_400, "NaN"],
        [1_700_172_800, "3.5"],
    ]}]}}
    row = gpu_rent.parse_range("B200", body)
    assert row["points"] == [[1_700_000_000, 3.25], [1_700_172_800, 3.5]]
    assert row["latest"] == 3.5
    assert row["points"][0][0] < 10_000_000_000


def test_parse_range_empty_is_unavailable():
    row = gpu_rent.parse_range("H100 SXM", {"data": {"result": []}})
    assert row["unavailable"] is True
    assert row["points"] == []


def test_gpu_rent_keeps_partial(monkeypatch):
    def fetch(gpu):
        if gpu == "B200":
            return {"data": {"result": [{"values": [[1_700_000_000, "4.2"]]}]}}
        raise RuntimeError("down")

    out = gpu_rent.gpu_rent(fetch)
    assert out["series"][0]["latest"] == 4.2
    assert out["series"][1]["error"]
    assert "分组" in out["note"]
