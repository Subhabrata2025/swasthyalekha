# Clinic Appointment Software - Corrected Executable Project

Corrected flow:
1. Patient books appointment and gets Appointment ID like APPO00001.
2. Appointment appears in Doctor Portal Appointment List.
3. Doctor clicks Registered beside appointment.
4. Patient appears in Patient Registered List for current date.
5. Appointment List and Registered Patient List are separate.

Install:
pip install -r requirements.txt

New DB:
mysql -u root -p < database\clinic_db.sql

Existing DB:
mysql -u root -p < database\update_existing_db.sql

Run:
python app.py
or double-click run_app.bat

Doctor Login:
admin / Admin@123


New in this version:
- Age auto-calculates from DOB in patient registration and appointment.
- Doctor, Post Office, District and State masters added.
- Appointment Registered button opens filled registration form first.
- Patient registration has New Patient / Review Patient option.


## WhatsApp Cloud API Setup

Add these values in `.env`:

```env
WHATSAPP_API_VERSION=v20.0
WHATSAPP_TOKEN=your_meta_whatsapp_cloud_api_token
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
PUBLIC_BASE_URL=https://yourdomain.com
```

Features:
- Patient registration message is sent after registration.
- Final prescription page has `Send on WhatsApp`.
- Prescription summary is sent as text.
- PDF document is sent only when `PUBLIC_BASE_URL` is a public HTTPS domain.

Important:
- Localhost PDF cannot be sent as WhatsApp document.
- For production/outside 24-hour service window, use approved WhatsApp template messages.


## All requested workflow update

Added:
1. Appointment date/time cannot be earlier than current system date/time.
2. Patient can update or cancel appointment from patient portal.
3. Exit from registration form returns to doctor dashboard.
4. Clinical form has Save, Print Preview and Exit.
5. Patient portal has prescription history by visit date with View/Download PDF.
6. Test report section:
   - Shows doctor-advised tests by visit date.
   - Select test name into form.
   - Patient/Doctor can enter result, normal range, remarks.
   - JPG/PNG/PDF report upload.
   - Uploaded reports are viewable from both Doctor and Patient portal.

If using an existing DB, run:
mysql -u root -p < database\update_existing_db.sql


## Modern UI Style Update

This version includes:
- Modern glass-style login page
- Responsive sidebar navigation
- New dashboard shell
- Modern cards, forms, tables and buttons
- Cleaner prescription and test report screens
- Existing backend logic preserved


## Doctor Test Report and Full Redesign Fix

Updated:
- Test Report button added directly in Doctor Dashboard appointment actions.
- Test Report button added in Registered Patient list.
- Test Report button added in Review Patient search result.
- Doctor and Patient Test Report screen redesigned as a dedicated Test Report Center.
- Dashboard redesigned with stat cards, modern filter bar, card tables and better action buttons.
- Complete CSS redesign with sidebar layout, cards, modern tables, buttons and responsive behavior.
