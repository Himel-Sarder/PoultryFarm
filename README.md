# PoultryFarm — Poultry Farm Management & Marketplace System

A full-stack Django web application connecting verified poultry farmers (**Sellers**) with customers (**Buyers**) across Bangladesh. Built with a unified **Crimson-Rose** UI theme, real-time AJAX interactions, ReportLab PDF invoice generation, an AI Poultry Assistant, and one-click Render Blueprint deployment.

---

## Table of Contents
- [Key Features](#-key-features)
- [System Architecture Diagram](#-system-architecture-diagram)
- [Database Entity-Relationship Diagram](#-database-entity-relationship-diagram)
- [Order, Checkout & PDF Invoice Flow](#-order-checkout--pdf-invoice-flow)
- [List of Techniques & Technologies](#-list-of-techniques--technologies)
- [Project Structure](#-project-structure)
- [Quick Local Setup](#-quick-local-setup)
- [Demo Credentials](#-demo-credentials)
- [Running Tests](#-running-tests)
- [Deploying to Render](#-deploying-to-render)

---

## Key Features

| Module | Capabilities |
| :--- | :--- |
| **Accounts & Auth** | Custom email-based authentication (`User` model), Buyer/Seller role separation, profile cover & live avatar preview, password change |
| **Verified Farms** | Farm directory with search, farm detail storefront, category filtering, seller dashboard (`my_farm`), and farm verification badges |
| **Products Catalog** | Multi-image product CRUD, category/farm/price-range/in-stock filters, sorting (`newest`, `price_asc`, `price_desc`, `rating`), pagination, reviews & star ratings |
| **Cart & Checkout** | Stock-validated cart & quantity stepper, multi-seller order splitting, bKash & Nagad TrxID payment, live AJAX coupon validation |
| **Orders & PDF Invoice** | Visual order progress tracker (`Order Placed → Processing → Delivered`), buyer cancellation with automatic stock restoration, **ReportLab PDF Invoice** download |
| **Community Farm Feed** | Seller post composer with live image preview, search & farm filter, AJAX likes/comments, and verified farm spotlight |
| **Messaging & AI Assistant** | Buyer ↔ Seller direct chat (with PRG pattern and unread counts) + **AI Poultry Assistant** querying live available products & poultry Q&A |
| **Notifications** | Activity center with category tabs (`All`, `Orders`, `Messages`, `Social`), unread highlights, and one-click mark-as-read redirects |

---

## System Architecture Diagram

```mermaid
flowchart TD
    Client["Web Browser (Bootstrap 5 + Vanilla JS)"] -->|"HTTPS / HTTP"| Gunicorn["Gunicorn WSGI Server"]
    Gunicorn --> WhiteNoise["WhiteNoise Static Middleware"]
    Gunicorn --> Django["Django MVT Core (poultry_farm)"]

    subgraph Apps["Modular Django Apps"]
        Accounts["accounts (Custom User & Auth)"]
        Farms["farms (Farm Profiles & Dashboard)"]
        Products["products (Catalog, Filters, Coupons)"]
        Orders["orders (Cart, Checkout, PDF Invoices)"]
        Social["social (Community Feed, Likes, Comments)"]
        Chat["chat (Direct Messaging & AI Assistant)"]
        Notifications["notifications (Activity Alerts)"]
    end

    Django --> Apps
    Orders -->|"ReportLab"| PDF["PDF Invoice Generator"]
    Apps -->|"Django ORM"| DB[("SQLite (Dev) / PostgreSQL (Render)")]
    Apps -->|"Pillow"| Media["Media Storage (/media/)"]
```

---

## Database Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o| FarmProfile : "owns (seller)"
    User ||--o{ Product : "lists"
    Product ||--o{ ProductImage : "has"
    Product ||--o{ Review : "receives"
    User ||--o| Cart : "has (buyer)"
    Cart ||--o{ CartItem : "contains"
    Product ||--o{ CartItem : "referenced in"
    User ||--o{ Order : "places / fulfills"
    Order ||--o{ OrderItem : "contains"
    User ||--o{ FarmPost : "publishes"
    FarmPost ||--o{ PostLike : "receives"
    FarmPost ||--o{ PostComment : "receives"
    User ||--o{ ChatMessage : "sends / receives"
    User ||--o{ Notification : "receives"
```

---

## Order, Checkout & PDF Invoice Flow

```mermaid
sequenceDiagram
    actor Buyer
    participant UI as "Checkout UI (checkout.html)"
    participant Views as "orders/views.py"
    participant DB as "Database (Atomic Tx)"
    participant PDF as "ReportLab (order_pdf_view)"

    Buyer->>UI: Enter coupon code & click Apply
    UI->>Views: POST /products/validate-coupon/
    Views-->>UI: JSON {valid, discount, message}
    Buyer->>UI: Submit delivery address, bKash/Nagad & TrxID
    UI->>Views: POST /orders/checkout/
    Views->>DB: Validate stock & group cart items by seller
    DB-->>Views: Create Order + OrderItems, deduct stock, notify seller & buyer
    Views-->>Buyer: Redirect to /orders/my-orders/
    Buyer->>PDF: GET /orders/<id>/pdf/
    PDF-->>Buyer: Download PoultryFarm_Order_<id>.pdf
```

---

## List of Techniques & Technologies

### 1. Backend & Architecture Techniques
- **Modular Django MVT Architecture**: Clean separation across 7 domain apps (`accounts`, `farms`, `products`, `orders`, `social`, `chat`, `notifications`).
- **Custom User Model (`AbstractBaseUser`)**: Email-first authentication with role-based access (`is_buyer`, `is_seller`) and custom profile/farm guards.
- **Atomic Database Transactions (`transaction.atomic()`)**: Ensures checkout stock validation, stock deduction, multi-seller order creation, coupon usage increment, and cart clearing succeed or roll back together.
- **Query Optimization**: Uses `select_related`, `prefetch_related`, and ORM annotations (`Coalesce(Avg('reviews__rating'), 0.0)`) to minimize N+1 queries on catalog, feed, and order pages.
- **Post-Redirect-Get (PRG) Pattern**: Applied on form submissions (including chat messaging and order updates) to prevent duplicate submissions on browser refresh.
- **Context Processors**: Global `cart_count` and `notification_count` injected into every template.
- **Dynamic PDF Generation**: Server-side invoice rendering with **ReportLab** (`SimpleDocTemplate`, `Table`, `TableStyle`, custom brand colors) streamed as `application/pdf`.

### 2. Frontend & UI/UX Techniques
- **CSS Design Tokens & Theme Mapping**: Centralized `:root` variables (`--brand-dark`, `--brand-primary`, `--brand-mid`, `--brand-light`, `--brand-accent`) mapped onto Bootstrap 5 utilities (`--bs-success`, `--bs-success-rgb`, `.btn-brand`).
- **Fixed Translucent Pattern Backdrop**: `body::before` with `position: fixed`, `z-index: -1`, `pointer-events: none`, and controlled `opacity` behind high-contrast `.surface-card` containers.
- **Asynchronous Fetch API + CSRF Protection**:
  - Live coupon validation on checkout (`/products/validate-coupon/`).
  - Real-time post likes and comments on the Community Farm Feed (`/social/post/<id>/like/`, `/social/post/<id>/comment/`).
  - Instant AI Poultry Assistant responses (`/chat/ai/`).
- **XSS-Safe DOM Manipulation**: Client-side comment and chat message rendering uses `textContent` instead of raw `innerHTML` for user-supplied text.
- **Client-Side FileReader Previews**: Instant image previews before upload on the Profile Editor, Add/Edit Product gallery, and Farm Post composer.
- **Responsive Layout & Micro-Interactions**: Bootstrap 5 grid, sticky sidebars, hover elevation, toast notifications (`showToast`), and CSS progress-tracker connectors.

### 3. Security & Deployment Techniques
- **Environment-Driven Configuration**: `DEBUG`, `SECRET_KEY`, `DATABASE_URL`, and `RENDER_EXTERNAL_HOSTNAME` read from environment variables.
- **Production HTTPS & Proxy Hardening**: `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, and `CSRF_TRUSTED_ORIGINS` enabled when `DEBUG=False`.
- **Static Asset Serving with WhiteNoise**: `CompressedStaticFilesStorage` serves `staticfiles/` directly from Gunicorn without a separate CDN.
- **Dual Database Support**: Automatic switch between **PostgreSQL** (`dj-database-url` with SSL) on Render and **SQLite** for local development.

---

## Project Structure

```text
PoultryAI-main/
├── accounts/           # Custom User model, auth, buyer/seller profile & KPIs
├── farms/              # Farm profiles, verification, farm detail & seller dashboard
├── products/           # Product CRUD, multi-image gallery, filters, coupons, reviews
├── orders/             # Cart, checkout, order lifecycle, ReportLab PDF invoices
├── notifications/      # Activity center with type filters & unread tracking
├── social/             # Community farm feed, posts, likes, comments
├── chat/               # Direct buyer-seller messaging & AI Poultry Assistant
├── templates/          # Responsive Django HTML templates
├── static/
│   ├── css/style.css   # Crimson-Rose theme tokens, cards, and components
│   ├── js/main.js      # Fetch helpers, toast notifications, XSS-safe DOM updates
│   └── images/         # Local SVG/image assets
├── media/              # User-uploaded farm, product, post, and profile images
├── poultry_farm/       # Project settings, root URLs, home view, and test suite
├── build.sh            # Render build script (pip install, collectstatic, migrate)
├── render.yaml         # Render Blueprint (Web Service + PostgreSQL database)
├── requirements.txt    # Python dependencies
└── manage.py
```

---

## Quick Local Setup

1. **Create & activate a virtual environment**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux/Mac:
   source venv/bin/activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run migrations & load sample data**
   ```bash
   python manage.py migrate
   python manage.py create_sample_data
   python manage.py collectstatic --noinput
   ```

4. **Start the development server**
   ```bash
   python manage.py runserver
   ```
   Open **http://127.0.0.1:8000/** in your browser.

---

## Demo Credentials

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@poultry.com` | `admin123` |
| **Seller** | `rahim@farm.com` | `seller123` |
| **Seller** | `karim@farm.com` | `seller123` |
| **Seller** | `fatima@farm.com` | `seller123` |
| **Buyer** | `buyer@test.com` | `buyer123` |

- **Demo Coupon**: `WELCOME10` (10% discount on orders above ৳200)
- **Demo Merchant Number (bKash / Nagad)**: `01745532992`

---

## Running Tests

```bash
python manage.py test
```
The test suite in `poultry_farm/tests.py` verifies public catalog/farm filtering, buyer cart & checkout with coupon validation, stock deduction and order cancellation restoration, ReportLab PDF invoice generation, social feed likes/comments, direct chat PRG, AI assistant responses, and the buyer profile page.

---

## Deploying to Render

This repository includes `render.yaml` and `build.sh` for zero-config Blueprint deployment:

1. Push the project to a GitHub or GitLab repository.
2. In the **Render Dashboard**, select **New → Blueprint** and connect your repository.
3. Render automatically provisions the `poultry_farm_db` PostgreSQL database and deploys the `poultry-farm` web service using `bash build.sh` and `gunicorn poultry_farm.wsgi:application`.
