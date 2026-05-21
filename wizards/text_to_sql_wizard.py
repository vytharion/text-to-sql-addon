"""Transient wizard: take a Vietnamese question, parse it, run ORM search,
write a QueryLog row, and open the result list in the standard Odoo
list view of the detected entity.

Design choice: the wizard NEVER builds raw SQL by string concat. The
parser produces an Odoo domain (list of triples) and we hand that to
the ORM. `rendered_sql` is captured purely for audit / debug — it is
NOT executed.
"""

import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models import vn_parser


class TextToSqlWizard(models.TransientModel):
    _name = 'm.text_to_sql.wizard'
    _description = 'Wizard hoi tieng Viet -> truy van Odoo'

    input_text = fields.Text(
        string='Cau hoi tieng Viet',
        required=True,
        help='Vi du: "don hang thang nay tong tien lon hon 1 trieu"',
    )
    rationale = fields.Text(
        string='Phan tich',
        readonly=True,
        help='Parser giai thich entity + domain da dung.',
    )
    rendered_sql = fields.Text(
        string='SQL preview (co tham so)',
        readonly=True,
        help='SQL voi placeholder %s — chi de debug, KHONG chay raw.',
    )
    sql_params = fields.Char(
        string='Tham so binding',
        readonly=True,
    )
    result_count = fields.Integer(
        string='So ket qua',
        readonly=True,
    )
    last_log_id = fields.Many2one(
        'm.text_to_sql.query_log',
        string='Log entry',
        readonly=True,
    )

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        defaults.setdefault(
            'input_text',
            'don hang trong thang nay co tong tien lon hon 1 trieu',
        )
        return defaults

    def _parse_or_raise(self):
        """Run the pure-Python parser. Convert ValueError -> UserError so
        Odoo shows it as a friendly dialog instead of a 500 page."""
        try:
            return vn_parser.parse(self.input_text or '')
        except ValueError as exc:
            raise UserError(_('Khong parse duoc cau hoi: %s') % str(exc))

    def action_run(self):
        """Click 'Chay truy van' on the wizard -> open the result list view."""
        self.ensure_one()
        parsed = self._parse_or_raise()
        rendered_sql, params = parsed.render_sql()

        model = self.env[parsed.entity]
        # ORM-driven search — domain is a list of triples, params bound by Odoo.
        records = model.search(parsed.domain)

        log = self.env['m.text_to_sql.query_log'].create({
            'input_text': self.input_text,
            'entity': parsed.entity,
            'domain_text': repr(parsed.domain),
            'rendered_sql': rendered_sql,
            'sql_params': json.dumps(params, ensure_ascii=False, default=str),
            'result_count': len(records),
        })

        self.write({
            'rationale': parsed.rationale,
            'rendered_sql': rendered_sql,
            'sql_params': json.dumps(params, ensure_ascii=False, default=str),
            'result_count': len(records),
            'last_log_id': log.id,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': _('Ket qua: %s') % parsed.entity,
            'res_model': parsed.entity,
            'view_mode': 'list,form',
            'domain': [('id', 'in', records.ids)],
            'target': 'current',
            'context': {'create': False},
        }

    def action_preview(self):
        """'Xem truoc' button — parse but DO NOT run ORM search."""
        self.ensure_one()
        parsed = self._parse_or_raise()
        rendered_sql, params = parsed.render_sql()
        self.write({
            'rationale': parsed.rationale,
            'rendered_sql': rendered_sql,
            'sql_params': json.dumps(params, ensure_ascii=False, default=str),
            'result_count': 0,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
