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
        help='Odoo model tuong ung sau khi parse (vd: sale.order).',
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
        ondelete='set null',
    )

    @api.depends('input_text')
    def _compute_name(self):
        for record in self:
            text = (record.input_text or '').strip()
            record.name = (text[:60] + '...') if len(text) > 60 else (text or '(empty)')
