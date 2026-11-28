# reclean — working e-commerce starter (COD + admin)

## Run on your computer
1. Install Python 3.10+.
2. Unzip this folder.
3. In the folder run:
   - Windows: `py -m venv .venv` then `.venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Run `pip install -r requirements.txt`
5. Set a strong admin password and secret key before starting:
   - Windows PowerShell: `$env:ADMIN_PASSWORD="YourStrongPassword"; $env:SECRET_KEY="a-long-random-secret"`
   - macOS/Linux: `export ADMIN_PASSWORD='YourStrongPassword'; export SECRET_KEY='a-long-random-secret'`
6. Run `python app.py` and open `http://127.0.0.1:5000`.
7. Admin: `http://127.0.0.1:5000/admin/login`
   Default username: `admin`. Default password if you did not set one: `ChangeMe123!` — change it before any use.

## Included
- Storefront and product detail pages
- SQLite database (created automatically) with sample products
- Admin login
- Add/edit products, upload product photos, change prices and stock, hide products
- Order list, order detail, status and payment-status management
- COD checkout, stock validation and automatic stock decrement
- Online payment is explicitly a placeholder, not a real payment collection flow

## Production launch checklist (required)
This is a runnable starter, not a deployed/production-certified shop. Before public launch:
- Set strong unique `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`; use HTTPS.
- Use a production WSGI server (e.g. gunicorn) and persistent database/storage; configure backups.
- Add rate limiting, password reset, admin account management, audit logs, privacy policy, terms, shipping/returns policies and consent/legal disclosures.
- Verify GST, invoicing, shipping rates, delivery coverage, cancellation/refund and customer support process.
- Configure email/SMS/WhatsApp order notifications and shipping provider integration.
- For scale/multiple admins, migrate SQLite to PostgreSQL.
- Add real payment gateway later: create payment orders server-side and verify gateway signatures server-side. Never expose secret keys in frontend.
- Replace demo product descriptions and placeholder visual icons with your verified product information and actual product photos. The product upload field is available in Admin > Products & stock.
- Test checkout, inventory, order statuses, backups and security before taking real customer orders.

## Important
Customer/order information is stored locally in `reclean.db` on the machine/server where this app runs. Do not expose the local development server directly to the public internet.
