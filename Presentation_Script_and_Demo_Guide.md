# Kanto Coffee Web System (`Kanto_Kopi_WebSys`)
## Live Presentation Script & Step-by-Step Demo Guide *(No PPT — Live System Only)*

**Presenters:**
- **Alvin Jean De Guzman** *(Lead Presenter — Opening Hook, Core Architecture, Multi-Tab Security, Live Orders Queue, Philippine E-Wallet Payments & Receipt Printing, Counter POS, Sales & Revenue Ledger, Reports & Analytics, User Management, Technical Reliability)*
- **Eduardo Salim Jr.** *(Co-Presenter — Easy Parts: Cafe Problems & Visual Overview, Live Customer Menu & Mobile Ratio Demo, Admin Inventory & Stock Audit, Weekly Shift Roster, Limitations & Closing)*

**Target Duration:** 8–10 minutes *(100% Live Browser Demonstration — aligned with `Kanto_Coffee_WebSys_Documentation.pdf`)*

---

## Pre-Demo Setup Checklist (Do This 2 Minutes Before Presenting)

1. **Start the Django Server:**
   - **Windows:** `python manage.py runserver 0.0.0.0:8000`
   - **MacBook:** `source venv/bin/activate && python3 manage.py runserver 0.0.0.0:8000`
2. **Open 3 Browser Tabs (in this exact order):**
   - **Tab 1 — Customer Menu:** `http://127.0.0.1:8000/` *(keep this visible on screen while introducing the system)*
   - **Tab 2 — Staff Login:** `http://127.0.0.1:8000/login/` *(ready to sign in as `justine` / `staff123`)*
   - **Tab 3 — Admin Login:** `http://127.0.0.1:8000/login/` *(ready to sign in as `admin` / `admin123`)*
3. **Optional Mobile Phone Demo:** Connect your phone to the same Wi-Fi and open `http://<your-laptop-ip>:8000/`, OR simply press `F12` → **Toggle Device Toolbar** (`390×844` iPhone view) in Chrome/Edge.
4. **Demo Credentials Reference:**
   - **Admin:** `admin` / `admin123`
   - **Employee (Head Barista):** `justine` / `staff123`
   - **Employee (Cashier/Kitchen):** `eduardo` / `staff123`

---

## STEP-BY-STEP PRESENTATION & LIVE DEMO WORKFLOW

---

### PART 1: OPENING HOOK & SYSTEM INTRODUCTION *(~1.5 mins)*
> **Screen on Display:** Tab 1 — Live Customer Menu (`http://127.0.0.1:8000/`)

#### 1A. Opening Hook & Core Architecture *(ALVIN — Essential)*
> **ALVIN:** "Good morning/afternoon, everyone. Every busy rush hour costs a small cafe more than time—it leads to long counter queues, handwritten order mistakes, inaccurate stock counts, and disconnected sales records at closing.
>
> Today, we are presenting and demonstrating live the **Kanto Coffee Web-Based Ordering, Point of Sale, and Cafe Operations Management System**. I am **Alvin Jean De Guzman**, together with my partner **Eduardo Salim Jr.**
>
> Built with **Django and SQLite**, our system unifies the entire cafe workflow into a single web platform with **three distinct environments**: a public **Customer Ordering Portal**, a **Staff Operations Portal** for baristas and cashiers, and an **Admin Control Hub** for cafe management—all connected to one real-time database with atomic stock synchronization."

#### 1B. Visual Overview & Hand-off to Customer Demo *(EDUARDO — Easy Part)*
> **EDUARDO:** "Before we walk through the staff and admin tools, let's start right here on the **Customer Menu**—the exact interface customers see when they browse Kanto Coffee on a laptop, kiosk, or phone.
>
> We kept a clean dark obsidian and warm beige aesthetic with **16 studio-lit items**—8 Iced Coffees and 8 Food items—displayed in frosted glass cards with live pricing and real-time stock visibility."

---

### PART 2: CUSTOMER MENU, MOBILE AUTO-RATIO & LIVE ORDERING *(~2 mins)*
> **Screen on Display:** Tab 1 (`http://127.0.0.1:8000/`) — *Documentation Functionalities #1 & #2*

#### Step 2.1 — Browse Menu, Search & Scroll Morphism *(EDUARDO — Easy Part)*
1. **Scroll smoothly** down from the **`NEED COFFEE?`** banner (Iced Coffees) to the **`HUNGRY?`** banner (Food) so the panel sees the glass cards animate in cleanly.
2. **Type `Latte` in the search bar** → show instant live filtering → clear the search bar.
3. **Click the `FOOD` pill**, then back to **`ICED COFFEES`** to show category jumping.

#### Step 2.2 — Automatic Mobile Phone Ratio Demo *(EDUARDO — Easy Part)*
1. Press `F12` → click the **Mobile Device Toggle** (set to `390×844`), OR hold up your phone connected to the same Wi-Fi.
2. **Scroll briefly** on the phone layout and say:
   > **EDUARDO:** "When a customer opens the menu on their phone, the layout adjusts its aspect ratio automatically—the banners keep their exact proportions, the products switch into a clean 2-column glass grid, and there is zero sideways scrolling."
3. Turn off DevTools mobile toggle to return to full desktop view.

#### Step 2.3 — Product Modal, Cart & Live Order Submission *(EDUARDO — Easy Part)*
1. **Click the `Americano` card** to open the **frosted glass focus modal**:
   - Point out the live price (`₱105.00`), real-time stock count, and inline quantity stepper (`- 1 +`).
   - Click **`Add to Cart`** → point out the green confirmation toast and the **`CART 1`** badge updating without refreshing the page.
2. **Scroll to Food** → click **`Add to Cart`** directly on **`Burger`** (`₱150.00`).
3. **Click `CART`** in the top-right navbar:
   - Point out the live cart summary (prices are calculated directly from the database, never trusted from the browser).
   - Enter Customer Name / Table: **`Table 3 - Demo`**
   - Keep **Dine-in** selected
   - Enter Optional Note: **`Less ice on Americano`**
   - Click **`Make Order`**.
4. **Show the Live Order Status Tracker (`/order/<code/>`):**
   > **EDUARDO:** "Once submitted, the customer receives a unique order code and lands on this **3-step live order tracker**—**Placed, Confirmed, Completed**—which polls the server automatically every few seconds. Notice that customers cannot print receipts here; receipt handling is strictly secured for staff at the counter. Now I'll turn it over to Alvin to show the staff workflow and system security."

---

### PART 3: PER-TAB MULTI-ACCOUNT OWNERSHIP, LIVE ORDERS QUEUE, PH E-WALLETS & RECEIPT PRINTING *(~2.5 mins)*
> **Screen on Display:** Tab 1 → Tab 2 → Tab 3 → Tab 2 — *Documentation Functionalities #3, #4 & #5*

#### Step 3.1 — Customer Isolation & Per-Tab Multi-Account Login *(ALVIN — Core Essential)*
1. **Briefly point to `Staff Sign In`** at the top right of Tab 1 (Customer View):
   > **ALVIN:** "First, notice our account isolation. Even while staff and admins are actively signed in on other tabs, the customer view stays strictly separated and always opens the login form—never accidentally exposing an admin dashboard."
2. **Switch to Tab 2 (`http://127.0.0.1:8000/login/`)** → sign in as Employee **`justine`** / **`staff123`**:
   - Point out the **Employee Dashboard**: Justine only sees the 4 operational modules (**Dashboard, Orders, Counter POS, Schedule**), her personal upcoming shifts, and read-only low-stock warnings. Admin-only pages like Sales, Inventory editing, Reports, and Users are hidden and blocked by `@admin_required`.
3. **Switch to Tab 3 (`http://127.0.0.1:8000/login/`)** → sign in as Admin **`admin`** / **`admin123`** *at the exact same time*:
   - Show the **Admin Control Hub** with all 8 modules loaded.
4. **Switch back to Tab 2 and press `F5` (Refresh):**
   > **ALVIN:** "Normally in web apps, logging into a second account in the same browser overwrites the first tab because tabs share one session cookie. We solved this with custom **per-tab session middleware (`TabSessionAuthMiddleware`)**. Each tab gets its own isolated `_tab` identity, so **Justine (Staff)** and **Admin** stay logged in simultaneously with full account ownership—and logging out one tab never kicks out the other."

#### Step 3.2 — Live Orders Queue & Real-Time Customer Sync *(ALVIN — Core Essential)*
1. **In Tab 2 (`justine`), click `Orders`:**
   - Point out **`Table 3 - Demo`** sitting at the top of **Pending Customer Orders** with its exact items (`1× Americano`, `1× Burger`) and barista note (`Less ice on Americano`).
2. **Click `Confirm`** on **`Table 3 - Demo`**:
   - *(Quick 2-second peek at Tab 1)*: Show the panel that the customer's tracker automatically updated to **Step 2 — Confirmed · Preparing Order** without clicking refresh!
   - Return to **Tab 2 (`Orders`)**.

#### Step 3.3 — Philippine E-Wallet Payment, Reference # Validation & Receipt Modal *(ALVIN — Core Essential)*
1. **Click `Collect Payment`** on **`Table 3 - Demo`** to open the Payment Modal:
   - Point out the 3 payment methods: **`CASH` | `E-WALLET` | `CARD`**.
   - Click **`E-WALLET`**.
   - Open the **Philippine E-Wallet dropdown** to show all 8 supported local e-wallets: **GCash, Maya, GoTyme Bank, SeaBank, ShopeePay, GrabPay, Coins.ph, and PalawanPay**.
   - Select **`Maya`** (or **`GCash`**).
   - Type Reference Number: **`MYA-20261202-01`** *(mention that both frontend and backend block completion if the reference number is left blank)*.
   - Click **`Complete Payment & Deduct Stock`**.
2. **Show the Automatic "Print Receipt?" Modal:**
   > **ALVIN:** "The moment payment completes, stock is deducted inside an atomic database transaction with row locking, and the system prompts staff whether to print an official receipt or skip."
   - Point out the modal summary showing the total (`₱255.00`), **`E-Wallet (Maya)`**, and **`Ref: MYA-20261202-01`**.
   - Click **`Yes, Print Receipt`** *(press Cancel on the browser's print popup so the panel can inspect the slip)*.
   - Point out the clean **Official Order Slip** showing the order code, itemized breakdown, **`E-Wallet (Maya)`**, and **`Ref: MYA-20261202-01`**.
   - Click **`Back to Orders Queue`** *(point out that it returns cleanly to the Orders Queue while keeping Justine's tab session intact)*.
   - *(Optional 2-second peek at Tab 1)*: Customer tracker now shows **Step 3 — Completed**.

---

### PART 4: COUNTER POS WALK-IN SALE *(~1 min)*
> **Screen on Display:** Tab 2 (`justine`) → `Counter POS` — *Documentation Functionality #6*

#### Step 4.1 — Split-Pane Walk-In Sale with Instant Cash Change *(ALVIN — Core Essential)*
1. **Click `Counter POS`** in Tab 2:
   > **ALVIN:** "For walk-in customers who order directly at the counter instead of scanning the menu, staff use our split-pane **Counter POS**."
2. **Tap `Spanish Latte`** and **`Fries`** on the left product grid → show them immediately building the ticket on the right panel.
3. Keep **`CASH`** selected → click the **`₱500`** quick-cash button → point out the automatic **Change Due** calculation.
   - *(Mention that Counter POS also supports Card and all 8 Philippine E-Wallets with Reference Number capture, just like the Orders Queue.)*
4. Click **`Complete Counter Sale`** → when the **"Print Receipt?"** prompt appears, click **`No, Skip`**.
   > **ALVIN:** "Walk-in sales deduct stock immediately inside the same atomic transaction, ensuring online orders and counter orders can never oversell the last cup or burger. Now Eduardo will walk through our Admin Inventory and Staff Scheduling modules."

---

### PART 5: ADMIN INVENTORY, STOCK AUDIT & WEEKLY ROSTER *(~1.5 mins)*
> **Screen on Display:** Tab 3 (`admin`) — *Documentation Functionalities #8 & #9*

#### Step 5.1 — Inventory Management & Audited Restocking *(EDUARDO — Easy Part)*
1. **Switch to Tab 3 (`admin`)** and click **`Inventory`**:
   > **EDUARDO:** "Here in the **Admin Inventory Module**, management oversees all 16 menu items at a glance."
2. Point out the 4 KPI cards at the top: **Catalogue Items**, **Low Stock**, **Out of Stock**, and **Retail Stock Value**, plus the search, category, and stock-status filters.
3. **Demonstrate Quick Restock:** Click **`+`** next to any item (e.g., add `+5` units to **Burger** or **Americano**).
4. **Scroll down to `Recent Stock Movements`:**
   > **EDUARDO:** "Every single sale, void, and manual restock is automatically logged here with the timestamp, quantity change, new balance, and which staff or admin performed it—giving full inventory accountability. Also, categories with active products are protected from accidental deletion."

#### Step 5.2 — Weekly Shift Schedule & Roster *(EDUARDO — Easy Part)*
1. **Click `Schedule`** in Tab 3:
   - Point out the **Monday–Sunday Weekly Calendar** divided into **Opening, Mid-Shift, and Closing** rows with week navigation (`Prev / This Week / Next`).
   > **EDUARDO:** "Here, admins assign shifts linked directly to employee accounts. The database prevents double-booking the same employee on the same day, and every assigned shift immediately appears on that employee's personal dashboard. I'll hand back to Alvin for Sales, Reports, Users, and our technical wrap-up."

---

### PART 6: ADMIN DASHBOARD, SALES LEDGER (REF # SEARCH & CSV), REPORTS & USERS *(~2 mins)*
> **Screen on Display:** Tab 3 (`admin`) — *Documentation Functionalities #7 & #10*

#### Step 6.1 — Admin Control Hub Overview *(ALVIN — Core Essential)*
1. **Click `Dashboard`** in Tab 3:
   - Briefly highlight Today's Revenue, Completed Orders, Open Orders badge, Low Stock alerts, and the **7-Day Revenue Trend** chart.

#### Step 6.2 — Sales & Revenue Ledger + E-Wallet Reference # Search *(ALVIN — Core Essential)*
1. **Click `Sales`** in Tab 3:
   - Point out the two revenue pillars:
     - **Annual Revenue** *(cumulative yearly figure that never resets)*
     - **Monthly Sales Cycle** *(resettable at month-end via `Reset Monthly` using an immutable `SalesResetLog`, without ever deleting past receipts)*
   - Point out the **Payment Method Breakdown** (**Cash**, **E-Wallet**, **Card**).
2. **Demonstrate Reference Number Lookup:**
   - In the Transaction History search bar, type **`MYA-20261202-01`** and click **`Filter`**.
   - Show the exact order immediately surfacing with **`E-Wallet (Maya)`** and **`Ref: MYA-20261202-01`**.
   - Point out the **`Export Cycle CSV`** and **`Export All CSV`** buttons *(mention that exported spreadsheets include payment method, E-Wallet provider, and Reference Number for accounting reconciliation)*.

#### Step 6.3 — Reports & Analytics *(ALVIN — Core Essential)*
1. **Click `Reports`** in Tab 3:
   - Highlight the **Custom Date Range Filter**, **Daily Revenue Trend Chart**, **Busiest Hours of the Day**, **Category Revenue Split (Iced Coffees vs. Food)**, **Online vs. Counter POS Comparison**, and **Top Best-Selling Products**.

#### Step 6.4 — Role-Based User Management *(ALVIN — Core Essential)*
1. **Click `Users`** in Tab 3:
   - Point out Admin and Employee account creation, role badges, and built-in safety guards:
     > **ALVIN:** "Admins can create and manage staff accounts right here, and the system enforces safety checks—an admin cannot accidentally delete or demote their own active account, and staff accounts are strictly restricted to their operational modules."

---

### PART 7: SCOPE, LIMITATIONS & CLOSING *(~45 secs)*
> **Screen on Display:** Tab 3 (`admin` Dashboard) or Tab 1 (`Customer Menu`)

#### 7A. Technical Reliability & Scope *(ALVIN)*
> **ALVIN:** "To summarize our engineering scope: Kanto Coffee runs on **Django 6 and SQLite**, structured cleanly for both Visual Studio and VS Code. Every order and stock adjustment is protected by `@transaction.atomic` with `select_for_update()` row locking, server-side price snapshotting, per-tab multi-account session isolation, and automated unit tests covering the full order lifecycle, role permissions, and E-wallet validation."

#### 7B. Honest Limitations & Closing *(EDUARDO — Easy Part)*
> **EDUARDO:** "As noted in our documentation, the system currently operates as a local single-branch deployment without live third-party payment API callbacks—meaning staff verify E-wallet transfers manually and record the reference number—and uses standard browser printing rather than direct thermal printer drivers, leaving clear room for future expansion.
>
> That concludes our live presentation and demonstration of the **Kanto Coffee Web System**. Thank you for your time—we are now open for your questions."

---

## QUICK PANEL Q&A CHEAT-SHEET

| Likely Panel Question | Who Answers | Crisp 2-Sentence Answer |
| :--- | :---: | :--- |
| **"How do you prevent overselling if two people order the last item at the same time?"** | **Alvin** | Every stock change and order completion runs inside `@transaction.atomic` with `select_for_update()` row locking in `core/services.py`. If stock runs out mid-checkout, the transaction rolls back cleanly with an error message. |
| **"What happens to past sales if you delete a product or reset Monthly Sales?"** | **Alvin** | `OrderItem` stores a snapshot of the `product_name` and `price` at order time, so deleting or editing a product never alters past receipts. Clicking Reset Monthly only creates a `SalesResetLog` cutoff timestamp while preserving Annual Revenue and every historical order. |
| **"How do you verify E-Wallet payments like GCash or Maya?"** | **Alvin** | When staff select `E-Wallet`, they pick from 8 Philippine e-wallets and enter the customer's reference number. Both frontend and backend validation require the reference number, which is saved in the database, searchable in Sales History, printed on the official slip, and exported to CSV. |
| **"Why did you open 3 tabs—what happens if two accounts log in at the same time?"** | **Alvin** | Normally browsers share one cookie across tabs, causing one account to overwrite another. We implemented `TabSessionAuthMiddleware` so each tab holds its own `_tab` identity—Admin, Staff, and Customer views stay completely isolated in the same browser. |
| **"Can an employee open Admin pages like Sales or Users by typing the URL directly?"** | **Eduardo** | No—every admin view is locked with `@admin_required`. If an employee types `/portal/sales/` or `/portal/users/` directly, the system blocks them and redirects them back to their Employee Dashboard with an access notice. |
| **"Can customers order directly from their smartphones?"** | **Eduardo** | Yes—the menu automatically scales its banner aspect ratio, switches into a 2-column glass grid, converts the cart table into mobile cards, and keeps the 3-step live tracker compact on phone screens without horizontal scrolling. |
