# Scholarship Application Portal (Flask + MongoDB)

A classy, animated portal for scholarship applications with reviewer workflow:
- Student registration & login
- Admin login (static password) to view all applicants
- Upload certificates
- Choose scholarship (Academic / Sports / Clubs) and subcategory
- Confirm submission with certificate preview
- Email notification (SMTP optional; else stored as notifications and printed)
- Reviewer assignment, scoring, and admin decisions (approve/reject)
- Home dashboard with previous-year achievements

## Quickstart

1) **Install dependencies**
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

2) **Configure environment**
- Copy `.env.example` to `.env`
- Set `MONGODB_URI` (e.g., `mongodb://localhost:27017`)
- Set a strong `SECRET_KEY`
- Optionally set SMTP_* for real emails
- Change `ADMIN_STATIC_PASSWORD`

3) **Run MongoDB**
- Ensure MongoDB server is running locally or use a cloud URI.

4) **Start the app**
```bash
python app.py
```
The app seeds default data on first run:
- A reviewer account: `reviewer@example.com` / password `reviewer123`

5) **Login/Register**
- Students register/login at `/`
- Admin login at `/admin-login` using the static password from `.env`

6) **File uploads**
- Saved to `uploads/` folder; paths stored in DB.

## Project Structure
```
scholarship_portal/
  app.py
  requirements.txt
  .env.example
  templates/
  static/
  uploads/
```

## Notes
- This sample emphasizes clarity and learning. For production, add CSRF protection, validations, and stronger RBAC.
- For SMTP, typical values: Gmail requires App Passwords; many providers require TLS on port 587.
