import csv

import config
import main
import pytest


@pytest.fixture
def delivery_settings():
    return config.설정()


def _row(amount, category="분식"):
    return {
        "날짜": "2026-03-01",
        "음식종류": category,
        "금액": amount,
    }


def _section_rows(output, title):
    section = output.split(f"[{title}]\n", 1)[1].split("\n\n", 1)[0]
    rows = {}
    for line in section.splitlines():
        columns = line.split()
        if columns:
            rows[columns[0]] = " ".join(columns[1:])
    return rows


def test_delivery_order_config_uses_expected_domain(delivery_settings):
    assert delivery_settings["이름"] == "배달주문"
    assert delivery_settings["분류열"] == "음식종류"
    assert delivery_settings["수치열"] == "금액"
    assert delivery_settings["단위"] == "원"
    assert delivery_settings["최댓값"] == 80000


def test_valid_order_amount_is_kept_as_integer(delivery_settings):
    kept, discarded = main.정제([_row("12500")], delivery_settings)

    assert kept == [("2026-03-01", "분식", 12500)]
    assert discarded == {
        "수치가 비어 있음": 0,
        "숫자가 아님": 0,
        "범위 밖": 0,
    }


@pytest.mark.parametrize("amount", ["", "   ", None])
def test_blank_order_amount_is_discarded(amount, delivery_settings):
    kept, discarded = main.정제([_row(amount)], delivery_settings)

    assert kept == []
    assert discarded["수치가 비어 있음"] == 1


@pytest.mark.parametrize("amount", ["abc", "1250.5"])
def test_non_numeric_order_amount_is_discarded(amount, delivery_settings):
    kept, discarded = main.정제([_row(amount)], delivery_settings)

    assert kept == []
    assert discarded["숫자가 아님"] == 1


@pytest.mark.parametrize("amount", ["-10", "80001"])
def test_amounts_outside_allowed_range_are_discarded(
    amount, delivery_settings
):
    kept, discarded = main.정제([_row(amount)], delivery_settings)

    assert kept == []
    assert discarded["범위 밖"] == 1


def test_amount_boundaries_are_handled_correctly(delivery_settings):
    rows = [_row("-1"), _row("0"), _row("79999"), _row("80000")]

    kept, discarded = main.정제(rows, delivery_settings)

    assert kept == [
        ("2026-03-01", "분식", 0),
        ("2026-03-01", "분식", 79999),
        ("2026-03-01", "분식", 80000),
    ]
    assert discarded["범위 밖"] == 1


def test_analysis_outputs_totals_counts_maxima_and_average(
    capsys, delivery_settings, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    rows = [
        ("2026-03-01", "분식", 10000),
        ("2026-03-02", "분식", 20000),
        ("2026-03-03", "중식", 5000),
        ("2026-03-04", "중식", 9000),
    ]

    main.분석하고_출력하기(rows, delivery_settings)
    output = capsys.readouterr().out

    assert _section_rows(output, "분류별 합계") == {
        "분식": "30,000 원",
        "중식": "14,000 원",
    }
    assert _section_rows(output, "분류별 건수") == {
        "분식": "2 건",
        "중식": "2 건",
    }
    assert _section_rows(output, "분류별 최댓값") == {
        "분식": "20,000 원",
        "중식": "9,000 원",
    }
    assert "전체 평균: 11000.0 원" in output

    summary_path = tmp_path / "summary.csv"
    assert summary_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with open(summary_path, encoding="utf-8-sig", newline="") as f:
        summary = list(csv.reader(f))
    assert summary == [
        ["음식종류", "합계"],
        ["분식", "30000"],
        ["중식", "14000"],
    ]

    result_path = tmp_path / "결과.csv"
    assert result_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with open(result_path, encoding="utf-8-sig", newline="") as f:
        result = list(csv.reader(f))
    assert result == [
        ["음식종류", "합계", "건수", "최댓값"],
        ["분식", "30000", "2", "20000"],
        ["중식", "14000", "2", "9000"],
    ]


def test_delivery_csv_exists_and_loads(delivery_settings):
    rows = main.읽기(delivery_settings["파일"])
    assert len(rows) == 105


def test_missing_csv_raises_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        main.읽기(tmp_path / "missing.csv")


def test_duplicate_orders_are_preserved(delivery_settings):
    rows = [_row("10000"), _row("10000")]
    kept, discarded = main.정제(rows, delivery_settings)
    assert len(kept) == 2
    assert sum(discarded.values()) == 0
