# SmartDine — Multi-Restaurant Food Ordering & Smart Dining Platform

**Live Demo:** [https://foodordering-jjjcyrxvht8uuibsf2dury.streamlit.app/](https://foodordering-jjjcyrxvht8uuibsf2dury.streamlit.app/)

> **Note:** The Live Demo runs on Streamlit Community Cloud (`streamlit_app.py`) connected directly to the Django ORM with sample restaurants, menus, cart & checkout, order tracking, reviews, QR codes, and demand/waste forecasts. You can also run the full HTML/CSS/JS frontend + Django REST API locally using the instructions below.

## Features
- **Multi-Restaurant Discovery & Menus:** Browse restaurants, search by name/city, filter by category, and customize dishes (`less spicy`, `no onion`, `extra cheese`, `less oil`, `no sugar`, `extra crispy`).
- **Smart Food Recommendations & Tourist Mode:** Deterministic dietary (`vegetarian`, `vegan`, `gluten_free`, `low_calorie`, `high_protein`) and allergen exclusion filtering, plus city-based local specialty recommendations.
- **Multilingual UI:** Instant 6-language translation support (`English`, `Hindi`, `French`, `Spanish`, `German`, `Japanese`).
- **Cart & Atomic Checkout:** Guest cart in `localStorage` that syncs to the Django DB on login (`syncGuestCart`), plus transaction-safe order placement and 5-step order tracking.
- **Verified Reviews & Sentiment Summary:** Delivered-order review verification with rule-based sentiment classification.
- **Owner & Admin Panel:** Manage restaurants, categories, food items, QR code menus, order statuses, daily production/waste logs, and statistical 7-day demand / 28-day waste forecasts.

## Tech Stack
- **Backend:** Python 3.13, Django 6.1.3, Django REST Framework 3.18.3, Token Authentication, `django-cors-headers`, `qrcode`, `Pillow`, SQLite3
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (`fetch`, `localStorage`, `sessionStorage`)

## Run Locally

### 1. Start the Django Backend (Port 8000)
```bash
cd backend
python -m venv ../.venv
# Windows PowerShell:
..\.venv\Scripts\pip install -r requirements.txt
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_sample_restaurants
..\.venv\Scripts\python.exe manage.py runserver
```

### 2. Start the Frontend (Port 5500)
Open a second terminal in the `foodordering/` root folder (not inside `frontend/`):
```bash
python -m http.server 5500
```
Open: `http://127.0.0.1:5500/frontend/index.html`

## Run Backend Tests
```bash
cd backend
..\.venv\Scripts\python.exe manage.py test
```
