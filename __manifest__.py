{
    'name': 'Text to SQL (Vietnamese)',
    'version': '19.0.1.0.0',
    'summary': 'Bien cau hoi tieng Viet thanh truy van Odoo co tham so qua ORM',
    'description': """
Text to SQL (Vietnamese)
========================

Addon nhan dau vao tieng Viet tu nhien va sinh ra truy van Odoo
co tham so (parameterized) chay qua ORM. Khong dung string concat,
khong build SQL bang format-string.

Vi du:
    "tat ca don hang trong thang nay co tong tien lon hon 1 trieu"

Output:
    - Entity: sale.order
    - Domain: [('date_order', '>=', '2026-05-01'),
               ('date_order', '<=', '2026-05-31'),
               ('amount_total', '>',  1_000_000.0)]
    - SQL: SELECT * FROM sale_order
           WHERE date_order >= %s AND date_order <= %s
                 AND amount_total > %s
      params: ['2026-05-01', '2026-05-31', 1000000.0]
""",
    'category': 'Tools',
    'author': 'vytharion',
    'license': 'LGPL-3',
    'website': 'https://github.com/vytharion/text-to-sql-addon',
    'depends': ['base', 'sale', 'account'],
    'data': [
        'security/ir.model.access.csv',
        'views/wizard_view.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
