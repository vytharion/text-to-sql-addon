# text-to-sql-addon

Odoo CE 19 addon biến câu hỏi tiếng Việt tự nhiên thành SQL có tham số chạy qua ORM.

Ví dụ input:

> tat ca don hang trong thang nay co tong tien lon hon 1 trieu

Addon parse câu trên, tạo domain Odoo, gọi `sale.order.search(domain)`, log lại SQL đã render, và mở danh sách kết quả trong UI.

## Cài đặt nhanh

```bash
git clone https://github.com/vytharion/text-to-sql-addon.git
cp -r text-to-sql-addon /path/to/odoo/addons/text_to_sql_addon
./odoo-bin -c odoo.conf -d your_db -u text_to_sql_addon --stop-after-init
```

Sau khi cài, vào menu **Tools → Text to SQL → Truy vấn tiếng Việt**.

## Bài viết hướng dẫn

Bản full step-by-step: <https://odoo.nicedx.com/text-to-sql-addon/>
