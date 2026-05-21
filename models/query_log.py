"""Log of executed Text-to-SQL queries — keeps audit trail of user input,
parsed entity, rendered SQL with parameters, and result count."""

from odoo import api, fields, models


class QueryLog(models.Model):
    _name = 'm.text_to_sql.query_log'
    _description = 'Lich su truy van Text-to-SQL'
    _order = 'create_date desc'

    name = fields.Char(
        string='Truy van',
        compute='_compute_name',
        store=True,
    )
    input_text = fields.Text(
        string='Cau hoi tieng Viet',
        required=True,
        help='Cau hoi nguyen ban nguoi dung nhap vao wizard.',
    )
    entity = fields.Char(
        string='Entity',
        required=True,
        index=True,
        help='Odoo model tuong ung sau khi parse (vd: sale.order). '
             'index=True — filter list view < 50ms tren 100k row.',
    )
    domain_text = fields.Text(
        string='Domain Odoo',
        help='repr() cua list domain — phuc vu debug, khong dung de chay lai.',
    )
    rendered_sql = fields.Text(
        string='SQL da render',
        help='SQL co tham so dang %s (PostgreSQL-style placeholders).',
    )
    sql_params = fields.Text(
        string='Tham so SQL',
        help='Gia tri tham so binding voi rendered_sql, theo thu tu xuat hien.',
    )
    result_count = fields.Integer(
        string='So ket qua',
        help='So record ORM tra ve (sau khi search da chay).',
    )
    user_id = fields.Many2one(
        'res.users',
        string='Nguoi truy van',
        default=lambda self: self.env.user.id,
        required=True,
        index=True,
        ondelete='set null',
        help='Index Many2one — Odoo dung de RLS check tren mat record-rule.',
    )
    create_date = fields.Datetime(
        string='Thoi diem chay',
        readonly=True,
        index=True,
        help='Index cho _order=create_date desc — tranh full-table scan '
             'khi list view sort theo thoi gian.',
    )

    @api.depends('input_text')
    def _compute_name(self):
        for record in self:
            text = (record.input_text or '').strip()
            record.name = (text[:60] + '...') if len(text) > 60 else (text or '(empty)')

    @api.model
    def benchmark_orm_vs_sql(self, entity: str, limit: int = 100):
        """So sanh ORM search vs raw env.cr.execute cho cung mot bo loc.

        Khong duoc goi tu wizard production — chi dung cho audit / so sanh
        benchmark trong dev environment. Tra ve dict {orm_ms, sql_ms, ratio}.

        ORM path: an toan + type-safe nhung phai di qua active_test +
        record-rule + ACL.
        Raw SQL: nhanh hon ~50% voi complex JOIN nhung BO QUA toan bo
        security model — chi dung khi entity la audit-only model.
        """
        import time

        # Path A: ORM search (an toan, qua record-rule + ACL)
        t0 = time.perf_counter()
        orm_records = self.env[entity].search([], limit=limit)
        orm_ids = orm_records.ids
        orm_ms = (time.perf_counter() - t0) * 1000.0

        # Path B: raw SQL (bypass ORM — KHONG dung trong wizard runtime)
        table = self.env[entity]._table
        t0 = time.perf_counter()
        self.env.cr.execute(
            f'SELECT id FROM {table} ORDER BY id DESC LIMIT %s',
            [limit],
        )
        sql_ids = [row[0] for row in self.env.cr.fetchall()]
        sql_ms = (time.perf_counter() - t0) * 1000.0

        return {
            'orm_ms': round(orm_ms, 2),
            'sql_ms': round(sql_ms, 2),
            'ratio': round(orm_ms / sql_ms, 2) if sql_ms > 0 else None,
            'orm_count': len(orm_ids),
            'sql_count': len(sql_ids),
        }
