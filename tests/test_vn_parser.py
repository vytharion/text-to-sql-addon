"""Unit tests for the pure-Python Vietnamese parser.

Run as plain pytest (no Odoo runtime needed):

    python3 -m pytest tests/test_vn_parser.py -v

Inside Odoo, these are also picked up by:

    odoo-bin -i text_to_sql_addon --test-enable --stop-after-init -d test_db
"""

import importlib.util
from datetime import date
from pathlib import Path

# Load vn_parser as a standalone module bypassing the `models` package
# (whose __init__.py imports query_log.py which depends on Odoo runtime).
_VN_PARSER_PATH = Path(__file__).resolve().parents[1] / 'models' / 'vn_parser.py'
_spec = importlib.util.spec_from_file_location('vn_parser', _VN_PARSER_PATH)
assert _spec is not None and _spec.loader is not None
vn_parser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vn_parser)


FIXED_TODAY = date(2026, 5, 15)


def test_strip_accents_full_diacritics():
    assert vn_parser.strip_accents('Đơn Hàng') == 'don hang'
    assert vn_parser.strip_accents('hoá đơn') == 'hoa don'
    assert vn_parser.strip_accents('TỔNG TIỀN') == 'tong tien'


def test_parse_basic_sale_order_with_amount():
    result = vn_parser.parse(
        'tat ca don hang trong thang nay co tong tien lon hon 1 trieu',
        today=FIXED_TODAY,
    )
    assert result.entity == 'sale.order'
    assert result.table == 'sale_order'
    assert ('date_order', '>=', '2026-05-01') in result.domain
    assert ('date_order', '<=', '2026-05-31') in result.domain
    assert ('amount_total', '>', 1_000_000.0) in result.domain


def test_parse_renders_parameterized_sql():
    result = vn_parser.parse(
        'don hang thang nay tong tien lon hon hoac bang 5 trieu',
        today=FIXED_TODAY,
    )
    sql, params = result.render_sql()
    # SQL must NOT contain the literal number — it stays as %s.
    assert '%s' in sql
    assert '5000000' not in sql
    assert '5,000,000' not in sql
    # Params must hold the value separately.
    assert 5_000_000.0 in params


def test_parse_diacritics_preserved():
    """Should accept both bare-ASCII and full Vietnamese diacritics."""
    a = vn_parser.parse('don hang hom nay', today=FIXED_TODAY)
    b = vn_parser.parse('đơn hàng hôm nay', today=FIXED_TODAY)
    assert a.entity == b.entity
    assert a.domain == b.domain


def test_parse_invoice_entity():
    result = vn_parser.parse(
        'hoa don thang nay tong tien lon hon 10 trieu',
        today=FIXED_TODAY,
    )
    assert result.entity == 'account.move'
    assert ('amount_total', '>', 10_000_000.0) in result.domain


def test_parse_partner_no_amount():
    """khach hang has no amount_field; amount clause MUST be ignored."""
    result = vn_parser.parse(
        'khach hang trong thang nay co doanh so lon hon 1 trieu',
        today=FIXED_TODAY,
    )
    assert result.entity == 'res.partner'
    # date_field still applied
    assert any(triple[0] == 'create_date' for triple in result.domain)
    # but no amount filter
    assert not any(triple[0] == 'amount_total' for triple in result.domain)


def test_parse_empty_raises():
    try:
        vn_parser.parse('')
    except ValueError as exc:
        assert 'rong' in str(exc)
    else:
        raise AssertionError('Expected ValueError on empty input')


def test_parse_unknown_entity_raises():
    try:
        vn_parser.parse('cho toi mot ly cafe')
    except ValueError as exc:
        assert 'entity' in str(exc).lower()
    else:
        raise AssertionError('Expected ValueError on unknown entity')


def test_operator_longest_match_wins():
    """'lon hon hoac bang' should match BEFORE 'lon hon'."""
    result = vn_parser.parse(
        'don hang thang nay tong tien lon hon hoac bang 2 trieu',
        today=FIXED_TODAY,
    )
    triples = [t for t in result.domain if t[0] == 'amount_total']
    assert triples == [('amount_total', '>=', 2_000_000.0)]
