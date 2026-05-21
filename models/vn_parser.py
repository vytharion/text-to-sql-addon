"""Vietnamese NL -> Odoo domain parser.

Pure-Python module, no Odoo imports — keeps the parser unit-testable
outside an Odoo runtime. Returns a ParsedQuery dataclass that the
wizard then feeds to ORM.search().
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

# Map Vietnamese entity nouns -> Odoo model + relevant fields.
# Order matters in _detect_entity: longer keys are matched first.
ENTITY_MAP = {
    'don hang': {
        'model': 'sale.order',
        'table': 'sale_order',
        'amount_field': 'amount_total',
        'date_field': 'date_order',
    },
    'hoa don': {
        'model': 'account.move',
        'table': 'account_move',
        'amount_field': 'amount_total',
        'date_field': 'invoice_date',
    },
    'khach hang': {
        'model': 'res.partner',
        'table': 'res_partner',
        'amount_field': None,
        'date_field': 'create_date',
    },
    'san pham': {
        'model': 'product.product',
        'table': 'product_product',
        'amount_field': 'list_price',
        'date_field': 'create_date',
    },
}

# Order matters: longer phrases matched first so "lon hon hoac bang"
# wins over "lon hon".
OPERATOR_MAP = {
    'lon hon hoac bang': '>=',
    'nho hon hoac bang': '<=',
    'lon hon': '>',
    'nho hon': '<',
    'bang': '=',
    'khac': '!=',
}

# Scale multipliers for VND amounts.
SCALE_MAP = {
    'ty': 1_000_000_000,
    'trieu': 1_000_000,
    'nghin': 1_000,
    'tram': 100,
}

# Diacritic table — accept both "don hang" (no accent) and "đơn hàng".
_ACCENT_TABLE = str.maketrans({
    'á': 'a', 'à': 'a', 'ả': 'a', 'ã': 'a', 'ạ': 'a',
    'ă': 'a', 'ắ': 'a', 'ằ': 'a', 'ẳ': 'a', 'ẵ': 'a', 'ặ': 'a',
    'â': 'a', 'ấ': 'a', 'ầ': 'a', 'ẩ': 'a', 'ẫ': 'a', 'ậ': 'a',
    'é': 'e', 'è': 'e', 'ẻ': 'e', 'ẽ': 'e', 'ẹ': 'e',
    'ê': 'e', 'ế': 'e', 'ề': 'e', 'ể': 'e', 'ễ': 'e', 'ệ': 'e',
    'í': 'i', 'ì': 'i', 'ỉ': 'i', 'ĩ': 'i', 'ị': 'i',
    'ó': 'o', 'ò': 'o', 'ỏ': 'o', 'õ': 'o', 'ọ': 'o',
    'ô': 'o', 'ố': 'o', 'ồ': 'o', 'ổ': 'o', 'ỗ': 'o', 'ộ': 'o',
    'ơ': 'o', 'ớ': 'o', 'ờ': 'o', 'ở': 'o', 'ỡ': 'o', 'ợ': 'o',
    'ú': 'u', 'ù': 'u', 'ủ': 'u', 'ũ': 'u', 'ụ': 'u',
    'ư': 'u', 'ứ': 'u', 'ừ': 'u', 'ử': 'u', 'ữ': 'u', 'ự': 'u',
    'ý': 'y', 'ỳ': 'y', 'ỷ': 'y', 'ỹ': 'y', 'ỵ': 'y',
    'đ': 'd',
})

_NUM_RE = re.compile(r'(\d+(?:[.,]\d+)?)\s*(ty|trieu|nghin|tram)?')


@dataclass
class ParsedQuery:
    """Result of parsing a Vietnamese query."""

    entity: str            # Odoo model name, e.g. 'sale.order'
    table: str             # PostgreSQL table name, e.g. 'sale_order'
    domain: list           # Odoo domain (list of triples)
    rationale: str         # Human-readable explanation for the UI
    raw_text: str          # Original input

    def render_sql(self) -> tuple[str, list]:
        """Render a parameterized SQL preview from the parsed domain.

        Returns (sql_string, params_list). The SQL uses PostgreSQL %s
        placeholders — DO NOT format-string the params back in.
        """
        if not self.domain:
            return (f'SELECT * FROM {self.table}', [])
        where_parts = []
        params = []
        for triple in self.domain:
            field, op, value = triple
            where_parts.append(f'{field} {op} %s')
            params.append(value)
        sql = (
            f'SELECT * FROM {self.table}\n'
            f"WHERE {' AND '.join(where_parts)}"
        )
        return (sql, params)


def strip_accents(text: str) -> str:
    """Lowercase + remove Vietnamese diacritics."""
    return text.lower().translate(_ACCENT_TABLE)


def _detect_entity(text: str):
    """Find the longest matching entity keyword in text."""
    for key in sorted(ENTITY_MAP, key=lambda k: -len(k)):
        if key in text:
            return key, ENTITY_MAP[key]
    return None, None


def _detect_time_window(text: str, today: date | None = None):
    """Match common Vietnamese time phrases. Return (start, end, label) or None."""
    today = today or date.today()
    if 'thang nay' in text:
        start = today.replace(day=1)
        if start.month == 12:
            end = date(start.year + 1, 1, 1) - timedelta(days=1)
        else:
            end = start.replace(month=start.month + 1) - timedelta(days=1)
        return (start, end, 'thang nay')
    if 'tuan nay' in text:
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        return (start, end, 'tuan nay')
    if 'hom nay' in text:
        return (today, today, 'hom nay')
    if 'nam nay' in text:
        return (date(today.year, 1, 1), date(today.year, 12, 31), 'nam nay')
    return None


def _parse_number(text: str):
    """Find the first numeric value with optional Vietnamese scale word."""
    match = _NUM_RE.search(text)
    if not match:
        return None
    base = float(match.group(1).replace(',', '.'))
    scale = SCALE_MAP.get(match.group(2), 1) if match.group(2) else 1
    return base * scale


def _detect_amount_clause(text: str, amount_field: str | None):
    """Build an (field, operator, value) triple from an amount phrase."""
    if not amount_field:
        return None
    for phrase in sorted(OPERATOR_MAP, key=lambda k: -len(k)):
        if phrase in text:
            tail = text[text.index(phrase) + len(phrase):].strip()
            value = _parse_number(tail)
            if value is not None:
                return (amount_field, OPERATOR_MAP[phrase], value)
    return None


def parse(text: str, today: date | None = None) -> ParsedQuery:
    """Parse a Vietnamese query into a ParsedQuery.

    Raises ValueError if the input is empty or the entity cannot be detected.
    The optional `today` argument is for deterministic unit tests.
    """
    if not text or not text.strip():
        raise ValueError('Cau hoi rong — vui long nhap noi dung')

    normalized = strip_accents(text)
    entity_key, info = _detect_entity(normalized)
    if not info:
        raise ValueError(
            'Khong nhan ra entity. Thu mot trong: '
            + ', '.join(sorted(ENTITY_MAP))
        )

    domain: list = []
    rationale: list = [f'Entity: {entity_key} -> {info["model"]}']

    window = _detect_time_window(normalized, today=today)
    if window and info['date_field']:
        start, end, label = window
        domain.append((info['date_field'], '>=', start.isoformat()))
        domain.append((info['date_field'], '<=', end.isoformat()))
        rationale.append(
            f'Thoi gian: {label} ({start.isoformat()} -> {end.isoformat()})'
        )

    amount = _detect_amount_clause(normalized, info['amount_field'])
    if amount:
        domain.append(amount)
        rationale.append(
            f'Loc gia tri: {amount[0]} {amount[1]} {amount[2]:,.0f}'
        )

    return ParsedQuery(
        entity=info['model'],
        table=info['table'],
        domain=domain,
        rationale=' | '.join(rationale),
        raw_text=text,
    )
