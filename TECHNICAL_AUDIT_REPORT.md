# Easybox Logistics Management Platform — Technical Audit Report

**Audit date:** 2026-11-18  
**Audit scope:** Existing source tree, Git state, configuration, Django models, REST APIs, tests, migrations, and current SQLite database metadata  
**Audit mode:** Read-only. No project files were changed except this report.

## Status legend

- **IMPLEMENTED** — Present in source and/or covered by passing tests.
- **TESTED** — Directly exercised by passing automated tests.
- **PARTIAL** — Some implementation exists but important pieces are missing or not verified.
- **MISSING** — No implementation evidence in the inspected source.
- **UNVERIFIED** — No executable or source evidence sufficient to conclude status.

# A. Executive Summary

The repository contains a **small, coherent Django/DRF backend** for authentication, vendor management, dispatching, rider delivery operations, and role-scoped order management. The implementation is stronger than a CRUD skeleton: it includes custom OTP authentication, token authentication, cross-vendor isolation tests, order status transitions, rider assignment, cancellation and fulfilment workflows, and audit log models.

**Overall frontend recommendation:** The core backend is sufficiently implemented for a first frontend integration phase, but it is **not yet production-ready or dashboard-complete**. Frontend development can proceed in a staged way if the team accepts a thin initial MVP scope and does not assume reporting, Shopify, WhatsApp, Excel export, Android, or production-grade API behaviors already exist.

The safest first frontend build is:

1. Authentication and current-user/session shell.
2. Super Admin vendor management and user management.
3. Vendor Admin and Dispatcher order workflow.
4. Rider delivery workflow.
5. Add Super Admin aggregation/reporting only after reporting APIs are implemented.

**Major blockers before broad frontend integration:**

- Add explicit pagination and a stable paginated response contract.
- Add CORS support for browser clients, or confirm same-origin/proxy routing and CSP deployment.
- Add dashboard summary/reporting endpoints and Excel export, if those features are in scope.
- Add Shopify and WhatsApp ingestion workflows if those integrations are required.
- Add direct password-management, invitation/reset, and admin audit-log read endpoints if required by the UI.
- Decide and implement rider assignment policy (currently only Super Admin may assign).
- Decide and implement API/payment settlement workflows (payment status is currently read-only in serializers).
- Supply and verify production secret, host, email, database, HTTPS, CORS, and cache configuration.

# B. Existing System Architecture

## B1. Repository and Django structure

The project is a Django project named `config` with four application areas:

- `users` — custom user model, OTP, token login, managed users/riders, audit logs.
- `vendors` — vendor model and vendor REST APIs.
- `orders` — order model, status transitions, rider workflows and order audit logs.
- `integrations` — currently a scaffold with no substantive integration implementation.

Supporting evidence:

- Installed apps: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:34)
- Root routing: [config/urls.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/urls.py:5)
- Django settings database and authentication: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:63)

The `integrations` app is present in the source tree but is not registered in `INSTALLED_APPS` and contains only empty scaffold files: [integrations/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/models.py:1), [integrations/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/views.py:1).

## B2. Database

- Database engine: SQLite, `db.sqlite3` ([config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:66)).
- Custom user model: `users.User` ([config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:111)).
- Time zone: Africa/Nairobi ([config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:102)).
- UUID primary keys are used for `User`, `Vendor`, and `Order`; order numbers are separate unique strings.
- The database is read-only-verified to contain: 6 users, 1 vendor, 1 order, 1 email OTP, 1 token, 0 order audit logs, 0 user-management audit logs. These are snapshot counts and do not establish live production activity.

## B3. Relationships

- `Vendor` has an optional `vendor_admin` foreign key and has a reverse user relationship via `User.vendor` ([vendors/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/models.py:37), [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py:43)).
- `Order.vendor` is mandatory and protected from deletion.
- `Order.rider` is optional and points to a user account.
- `Order.created_by` records the creating account.
- `OrderAuditLog` and `UserManagementAuditLog` retain actor/previous/new JSON values.
- User management audit log: [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py:85).
- Order audit log: [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py:190).

## B4. API architecture

- DRF, TokenAuthentication, and SessionAuthentication are configured globally.
- `IsAuthenticated` is the default permission, but individual APIs also apply role/inactivity checks.
- REST endpoints are grouped beneath `/api/auth/`, `/api/vendors/`, and `/api/orders/` ([config/urls.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/urls.py:5)).
- No pagination class is configured.
- No filtering backend is configured globally; order endpoints configure `SearchFilter` and a custom choice filter.
- No CORS configuration or `django-cors-headers` dependency was found.
- No OpenAPI/Swagger configuration or dedicated API documentation route was found.

## B5. Existing frontend

**MISSING.** No React, Vue, Angular, Next.js, Vite, or other frontend application was found in the repository. No frontend source directory or package manifest was found. Django templates, static frontend assets, and JavaScript application routes are absent. Django `/admin/` remains the only packaged UI evidence.

# C. Feature-by-Feature Implementation Assessment

| Area | Status | Evidence | Assessment |
|---|---|---|---|
| Custom user model | TESTED | [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py:19) | UUID users, phone login, role, vendor association, active state, staff/superuser flags. |
| Super Admin auth | TESTED | [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:65), [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:43) | Email plus password plus OTP. Phone login is explicitly disallowed for admin roles. |
| Vendor Admin auth | TESTED | [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:65), [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:43) | Email/password then OTP. Phone-based login is not allowed for admins. |
| Dispatcher auth | TESTED | [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:11) | Phone/password token login. |
| Rider auth | TESTED | [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:11) | Phone/password token login. |
| Vendor management | TESTED | [vendors/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/views.py:10), [vendors/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/serializers.py:8) | Create restricted to Super Admin; vendor Admin/Dispatcher receive a vendor-scoped list/detail. Super Admin can modify. |
| Dispatcher management | TESTED | [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:228), [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:41) | Super Admin and Vendor Admin create/manage; Vendor Admin only own dispatchers. |
| Rider management | TESTED | [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:253), [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:220) | Super Admin-only rider list/create/detail and activation. |
| Vendor isolation | TESTED | [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py:5), [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:48) | Vendor Admin/Dispatcher scoped to vendor; fail closed for inconsistent relationships. |
| Order creation/edit/cancel | TESTED | [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:69), [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:141) | Super Admin, Vendor Admin, and Dispatcher can create/edit/cancel permitted orders. |
| Status transitions | TESTED | [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py:153) | Explicit transition map enforced in fulfilment, cancellation, assignment, and rider delivery updates. |
| Rider assignment | TESTED | [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:209) | Super Admin-only assignment from READY_FOR_PICKUP. |
| Rider delivery updates | TESTED | [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:260) | Assigned rider can move through pickup, transit, delivered/failed states. |
| Rider history | TESTED | [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:312) | Last seven completed/failed days; rider or Super Admin only. |
| Shopify | MISSING | No ingestion URL, webhook, credentials, or integration implementation | `SHOPIFY` is only an order source choice and `external_order_id` is a text field. |
| WhatsApp | MISSING | No webhook or ingestion URL | `WHATSAPP` is only an order source choice. |
| Reporting | MISSING | No reporting view or endpoint | No vendor totals, success/failure aggregation, historical report, or dashboard summary. |
| Excel export | MISSING | No Excel endpoint/library integration found | No `.xlsx`/CSV response implementation. |
| Android app integration | UNVERIFIED/MISSING in repository | No Android project or mobile integration code | Backend APIs are generic enough to be consumed, but no mobile-specific contract or app code exists. |

# D. Authentication and Security Assessment

## D1. Implemented authentication

- Custom `AbstractBaseUser`/`PermissionsMixin` user model with phone-number username field: [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py:19).
- DRF token and Django session authentication: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:187).
- Super Admin and Vendor Admin login requires email/password and email OTP: [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:65), [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:11).
- Dispatcher and Rider log in with phone/password and receive a persistent DRF token.
- Logout deletes all tokens for the authenticated user: [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:180).
- OTP codes are hashed, expire after five minutes, permit five failed attempts, and are one-time: [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:8).
- OTP resend has a 60-second cooldown: [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:9).
- Password validation uses Django’s configured similarity, minimum, common-password, and numeric password validators: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:94).
- Password changes update user password and delete existing tokens: [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:138).
- Account deactivation is implemented and active status is checked by permissions: [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py:38).

## D2. OTP implementation

- OTP challenge records and expiry fields are in [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py:64).
- Six-digit cryptographically generated codes are hashed with Django password hashing before storage: [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:18).
- A successful or failed login result does not reveal whether an admin account exists for the email path; the serializer uses a dummy password hash for duplicates/missing accounts: [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:11).
- Challenging another user's OTP via UUID is not explicitly ownership-verified by frontend identity, but challenge lookup and user-role/activity checks constrain verification: [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py:80).
- Token issuance deletes an existing OTP token only in the issue flow and reuses/creates a token on verification.

## D3. Throttling

Two dimensions are configured: IP and identity/throttle target:

- Login IP: 30/minute.
- Login identity: 5/minute.
- OTP verification IP: 60/minute.
- OTP verification identity: 10/minute.
- OTP resend IP: 10/minute.
- OTP resend identity: 3/minute.

Evidence: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:189), [users/api/throttles.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/throttles.py:21).

**UNVERIFIED at scale:** the Django cache backend determines whether throttles are process-local or shared. No explicit cache configuration was found, so DRF likely uses the default local-memory cache in this configuration unless deployment settings override it externally.

## D4. Security risks and missing controls

- **Token expiry: MISSING.** DRF `authtoken` tokens have no expiry configured. Tokens remain valid until logout, password change, or deactivation. This is a medium/high operational risk for a logistics mobile/browser client.
- **Refresh/token rotation: MISSING.** No refresh JWT or token rotation mechanism was found.
- **CORS: MISSING/UNVERIFIED.** Browser frontend integration needs CORS headers or same-origin proxy routing; no CORS app or middleware is present.
- **Account invitation/reset workflow: PARTIAL.** Super Admin or Vendor Admin can create accounts and set passwords. No dedicated invitation, forgot-password, reset-token, or set-password endpoint was found.
- **Password-change endpoint: PARTIAL/MISSING.** A password can be changed during a managed user update (`PATCH/PUT` with password), but no dedicated self-service password-change endpoint or role-limited endpoint was found. The test suite demonstrates password changes invalidate tokens: [users/api/tests.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/tests.py:134).
- **Audit log read endpoints: MISSING.** Audit data is stored, but no API lists it.
- **Security headers: PARTIAL.** Secure cookies and basic content/referrer protection are configured. HSTS and a reverse-proxy/production HTTPS policy are not configured in source: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:124).
- **Secrets: PARTIAL.** Development can generate an ephemeral secret, but production rejects missing/weak Django secrets and requires hosts and SMTP settings: [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py:10).
- **Email delivery: IMPLEMENTED but externally UNVERIFIED.** SMTP settings are configurable, and tests cover delivery failure behavior; no real mailbox/SMTP credentials or delivery test was performed.
- **SQLite for production: NOT RECOMMENDED/UNVERIFIED.** SQLite is configured. Deployment concurrency, backups, and HA suitability are unverified.

## D5. Permission classes

- Role and active-state classes: [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py:28).
- Super Admin: full vendor/user/order visibility.
- Vendor Admin: own vendor, own dispatchers, own vendor orders.
- Dispatcher: own vendor orders and managed-order workflows for that vendor.
- Rider: only assigned orders and own completed history.
- Inactive users are blocked from protected endpoints.

# E. Vendor Isolation Assessment

**TESTED for implemented surfaces.**

- Vendor Admin/Dispatcher vendor resolution is centralized in `vendor_id_for_user()`: [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py:5).
- Vendor Admin without exactly one valid administration relationship fails closed.
- Dispatcher uses `User.vendor_id`.
- Vendor API lists and details are restricted by resolved vendor ID; Super Admin is global: [vendors/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/views.py:10).
- Vendor Admins cannot create vendors or modify vendor records.
- Order querysets are role-scoped by `orders_visible_to()`: [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:48).
- Vendor Admin/Dispatcher cannot create or edit an order for another vendor; tested.
- Rider visibility is restricted to assigned orders.
- Rider assignment API queries all orders but is Super Admin-only, rather than role-isolated by vendor assignment UI. Cross-vendor assignment by a Vendor Admin is therefore prevented; it is not an API access gap.
- A Vendor Admin cannot manage rider history or rider accounts through those endpoints.

**Potential gap:** A Super Admin can intentionally access all vendors and must be trusted. Vendor switching is not represented as a separate API/session property, so frontend state must derive the vendor from `/api/auth/me/` plus vendor API responses.

# F. Order Management Assessment

## F1. Model

The `Order` model supports:

- UUID and unique `EBX-<12 hex>` order number (generated at save): [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py:8).
- Manual, WhatsApp and Shopify source enum values: [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py:10).
- External order ID.
- Customer, address, area, collection point and instructions.
- Rider, status, outcome and completion time.
- COD/M-Pesa payment method and several payment statuses.
- Amount, fee and notes.
- Creator and timestamps.

## F2. Creation and editing

- Super Admin, Vendor Admin and Dispatcher can create; Riders cannot.
- Vendors must be active for order creation.
- Non-admin roles are limited to their vendor.
- `rider`, `status`, `delivery_outcome`, `completed_at`, `payment_status`, `created_by` and timestamps are read-only.
- Generic edits cannot move an order to another vendor.

Evidence: [orders/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/serializers.py:10), [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:69).

## F3. Statuses and transitions

The explicit transition graph contains pending, confirmed, processing, ready-for-pickup, assigned, picked up, in transit, delivered, failed and cancelled: [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py:153).

Notable workflow behavior:

- Pending may become confirmed, ready for pickup or cancelled.
- Confirmed/processing may become ready for pickup/cancelled.
- Ready for pickup may become assigned/cancelled.
- Assigned may become picked up/cancelled, and cancellation unassigns the rider.
- Pickup moves to in transit.
- In transit moves to delivered or failed.

There is no API state transition for PENDING to CONFIRMED or CONFIRMED to PROCESSING. They are only values in the transition map; generic order editing marks `status` read-only. Therefore, those transitions are **not exposed by a frontend-ready endpoint** and are missing or unverified.

## F4. Fulfilment, assignment and delivery

- Fulfilment sends ready candidates to READY_FOR_PICKUP: [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:178).
- Super Admin assignment requires READY_FOR_PICKUP and an active rider: [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:209).
- Rider updates delivery only for an assigned order and only along valid transitions: [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:260).
- Delivered/failed set delivery outcome and completion timestamp.

## F5. Order history and audit

- Audit models exist for create/edit/cancel/fulfilment/assignment/delivery.
- Audit creation is coupled with transaction operations, and tested rollback behavior exists.
- No audit-history API was found.
- No general order history endpoint for status change timeline exists.
- `RiderDeliveryHistoryView` is the only history-style API and has a fixed seven-day window.

## F6. Shopify and WhatsApp

**MISSING.**

- Source enum and external ID field exist.
- No webhook, signing, webhook secret, provider token, Shopify API client, sync job, idempotency logic, or WhatsApp provider integration exists.
- The `integrations` app is not registered and contains empty scaffolds.

# G. Rider Management Assessment

- Rider creation is Super Admin-only and always vendor-null: [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:253).
- Rider activation/deactivation is Super Admin-only; deactivation deletes rider tokens: [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:220).
- Riders login using phone/password.
- Riders see only orders whose `rider` equals the rider account.
- Riders can update assigned order statuses along the enforced transition graph.
- Rider history endpoint shows completed/failed deliveries from the previous seven days.
- No rider GPS location, proof of delivery, signature, photo, route, withdrawal, availability, or zone assignment model/API was found.
- No rider performance dashboard fields or API were found.
- No Android project or mobile API-specific endpoints were found. The existing REST contract might be usable but Android readiness is UNVERIFIED.

# H. API Endpoint Inventory

Base URLs:

- Authentication: `/api/auth/`
- Vendors: `/api/vendors/`
- Orders: `/api/orders/`

## H1. Authentication and user management

| Method | Endpoint | Request | Success response | Auth/permission | Status |
|---|---|---|---|---|---|
| POST | `/api/auth/login/` | `phone_number`+`password`, or `email`+`password` | Token + `_login_user_data()`; or OTP challenge | Public; login/IP throttles | TESTED |
| POST | `/api/auth/verify-otp/` | `challenge_id`, exactly six-digit `otp` | Token + user | Public; OTP throttles | TESTED |
| POST | `/api/auth/resend-otp/` | `challenge_id` | Success message | Public; resend throttles | TESTED |
| POST | `/api/auth/logout/` | Empty body | 204 | Token authentication + active user | TESTED |
| GET | `/api/auth/me/` | None | id, phone, email, names, role | Active authenticated user | TESTED |
| GET/POST | `/api/auth/users/` | GET; POST: phone, email, names, role, vendor, is_active, password | Paginated? no; user arrays/object | Super Admin or Vendor Admin; inactive blocked | TESTED |
| GET/PUT/PATCH | `/api/auth/users/<uuid>/` | PUT/PATCH user fields; role/vendor cannot change here | User object | Super Admin or own-vendor dispatcher scope | TESTED |
| GET/POST | `/api/auth/riders/` | GET; POST rider fields/password | Rider array/object | Super Admin | TESTED |
| GET/PATCH | `/api/auth/riders/<uuid>/` | PATCH `is_active` only | Rider object | Super Admin | TESTED |

Source: [users/api/urls.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/urls.py:15), [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py:65), [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py:41).

## H2. Vendor management

| Method | Endpoint | Request | Success response | Auth/permission | Status |
|---|---|---|---|---|---|
| GET/POST | `/api/vendors/` | GET filters not implemented; POST vendor fields plus optional vendor_admin | Vendor array/object | Authenticated; only Super Admin POST | TESTED |
| GET/PUT/PATCH | `/api/vendors/<uuid>/` | Vendor fields; optional vendor_admin | Vendor object | Authenticated; Super Admin modification | TESTED |

Vendor fields: `id`, `business_name`, `logo`, `contact_person`, `phone_number`, `email`, `physical_address`, `operating_areas`, `status`, `vendor_admin`, `created_by`, timestamps. Source: [vendors/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/serializers.py:8).

## H3. Orders

| Method | Endpoint | Request | Success response | Auth/permission | Status |
|---|---|---|---|---|---|
| GET/POST | `/api/orders/` | POST order fields; GET `search`, `status`, `source`, `payment_method` | Array/object | Active auth; create roles: Super/Vendor/Dispatcher | TESTED |
| GET/PUT/PATCH | `/api/orders/<uuid>/` | Mutable order fields; status/rider/payment/outcome read-only | Order object | Scoped active auth; modification roles exclude Rider | TESTED |
| POST | `/api/orders/<uuid>/cancel/` | Empty | Updated Order | Super/Vendor/Dispatcher in visible scope | TESTED |
| POST | `/api/orders/<uuid>/send-for-fulfilment/` | Empty | Updated Order | Super/Vendor/Dispatcher in visible scope | TESTED |
| POST | `/api/orders/<uuid>/assign-rider/` | `rider` UUID | Updated Order | Super Admin only | TESTED |
| POST | `/api/orders/<uuid>/delivery-update/` | `status` plus optional `delivery_notes` | Updated Order | Assigned Rider only | TESTED |
| GET | `/api/orders/rider-history/` | Optional `rider` query for Super Admin | Last seven completed/failed deliveries | Rider or Super Admin | TESTED |

Order field schema: [orders/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/serializers.py:10). Search/filter implementation: [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py:30).

## H4. API readiness observations

**Ready for frontend integration:**

- Authentication shell and current user.
- Vendor CRUD read/write for Super Admin and scoped read for Vendor Admin/Dispatcher.
- Managed dispatcher and rider APIs.
- Order list/detail/create/edit/cancel/fulfilment/assignment/delivery/history.

**Requiring backend work before production frontend integration:**

- Pagination.
- CORS or same-origin proxy contract.
- Dashboard summary and reporting aggregates.
- Public API schema.
- Password reset/invitation/self-service password endpoints.
- Audit log read endpoints.
- Payment/status transition APIs as decided.
- Shopify/WhatsApp webhooks and sync APIs.
- Excel/CSV export.
- Android-specific push/token integrations if required.

# I. Frontend Readiness Assessment

## I1. Role dashboards

### Super Admin

Available data:

- `/api/vendors/` — all vendors.
- `/api/auth/users/` — all non-rider users.
- `/api/auth/riders/` — all riders.
- `/api/orders/` — all orders.
- `/api/orders/rider-history/?rider=<uuid>` — rider history.

Missing dashboard aggregates:

- Total vendors by status.
- Orders by status across time.
- Revenue, fees and payment collection.
- Vendor success/failure rankings.
- Rider performance summaries.
- Dispatch queue and assignment workload.

### Vendor Admin

Available data:

- `/api/auth/me/` — identity and role.
- `/api/vendors/<uuid>/` — own vendor.
- `/api/auth/users/` — own dispatchers.
- `/api/orders/` — own-vendor orders.

Missing:

- A direct “my vendor summary” endpoint. Frontend must infer it from vendor and order APIs.
- Vendor performance/revenue/reporting endpoints.

### Dispatcher

Available data:

- Own-vendor order list/detail/create/edit/cancel/fulfilment.
- Own-vendor detail from vendor API.
- Cannot manage Rider API or assignment API.

Missing:

- Confirmed/processing transition endpoint; only generic edit does not expose status.
- Vendor-level available rider list. The rider APIs are Super Admin-only.
- Assignment view can only be provided by Super Admin, which may not match the desired dispatcher workflow.

### Rider

Available data:

- `/api/auth/me/`, login/logout.
- Assigned order list through `/api/orders/`.
- Detail through `/api/orders/<uuid>/`.
- Delivery updates.
- Seven-day history.

Missing:

- Dedicated `/rider/dashboard/` summary.
- Availability, route, earnings, GPS/location, proof of delivery and push notification fields.
- Rider performance statistics beyond raw history.

## I2. Navigation/routing

Recommended route groups:

- `/login`
- `/otp-verify`
- `/forbidden`
- `/super/vendors`, `/super/users`, `/super/riders`, `/super/orders`, `/super/reports`
- `/vendor/dashboard`, `/vendor/orders`, `/vendor/dispatchers`
- `/dispatcher/orders`, `/dispatcher/orders/new`, `/dispatcher/orders/:id`
- `/rider/dashboard`, `/rider/orders`, `/rider/orders/:id`, `/rider/history`

Role routing must be derived from `/api/auth/me/` and protected against rendering restricted routes. API authorization still remains the security boundary.

## I3. State and API integration

- Store token in memory or a secure browser storage approach; never assume session cookies work for cross-origin frontend without CORS/CSRF review.
- Send `Authorization: Token <key>` for protected endpoints.
- Centralize API errors, 401 logout behavior, 403 role denial, 429 throttling, 503 email delivery errors and DRF field validation maps.
- Add an API client that normalizes UUID, decimal, datetime and 204 responses.
- Do not rely on list response pagination until it is implemented; frontend can initially use existing arrays but must design components to accept paginated objects later.
- Keep vendor/rider/order models separate rather than duplicating role-specific authorization logic in UI.

## I4. Frontend blockers

**Hard blockers for a browser frontend:**

- CORS or reverse proxy contract is not defined.
- No API schema means less reliable request/response typing and endpoint documentation.
- No pagination contract makes scalable lists difficult.
- No real-time or webhook update mechanism was found; frontend will need polling or backend WebSocket/notifications for live dispatch updates.

**Scope blockers:**

- No reporting/dashboard API.
- No Excel export API.
- No Shopify/WhatsApp ingestion.
- No self-service password/reset flow.
- No rider assignment endpoint for Vendor Admin/Dispatcher if that is intended.

# J. Missing Functionality and Technical Blockers

1. **Shopify integration:** MISSING.
2. **WhatsApp order creation/workflows:** MISSING.
3. **Vendor performance analytics:** MISSING.
4. **Delivery success/failure reporting:** MISSING beyond rider history.
5. **Historical reporting and date-range reports:** MISSING.
6. **Excel/CSV export:** MISSING.
7. **Pagination:** MISSING.
8. **CORS/browser integration configuration:** MISSING/UNVERIFIED.
9. **OpenAPI API documentation:** MISSING.
10. **Dedicated password reset/invitation workflow:** MISSING.
11. **Dedicated self-service password-change endpoint:** MISSING/PARTIAL.
12. **Audit log read endpoint:** MISSING.
13. **Rider-proofing features:** MISSING.
14. **Live dispatch/location/tracking/push notifications:** MISSING.
15. **Payment settlement endpoint:** MISSING; `payment_status` is read-only.
16. **Confirmed/processing status transition endpoints:** MISSING/PARTIAL.
17. **Dedicated vendor summary/dashboard endpoint:** MISSING.
18. **Dedicated rider dashboard/performance endpoint:** MISSING.
19. **Android app source/integration verification:** UNVERIFIED.
20. **Production cache, database, HTTPS, CORS and email deployment verification:** UNVERIFIED.

# K. Testing and Quality Assessment

## K1. Test suite

Executed using `DJANGO_DEBUG=True ./venv/bin/python manage.py test`.

- **72 tests found and passing.**
- No failing tests in the executed suite.
- Django system checks: no issues.
- Migration consistency: `makemigrations --check --dry-run` reported no changes detected.

## K2. Test areas observed

- Settings security and environment configuration.
- Email OTP creation, expiry, reuse, attempts, resend, delivery errors.
- Login throttling and role restrictions.
- Password invalidation of tokens.
- Deactivated account behavior.
- Vendor user management and duplicate Vendor Admin conflict prevention.
- Vendor/dispatcher isolation.
- Order filtering and cross-vendor protection.
- Audit and transaction rollback behavior.
- Rider assignment and rider isolation.
- Seven-day rider history and status transitions.

Some test names are strong evidence of behavior because the tests execute HTTP APIs and database state, not merely source structure.

## K3. Missing coverage

- No frontend tests, no frontend exists.
- No real SMTP delivery test.
- No browser CORS test or browser integration test.
- No load/concurrency test for SQLite/throttles.
- No reporting/export tests because functionality is missing.
- No Shopify/WhatsApp tests because functionality is missing.
- No Android integration tests.
- No explicit coverage percentage or coverage configuration was found.
- No CI workflow was found in the inspected source tree; UNVERIFIED whether GitHub Actions or external CI exists.
- No API schema snapshot/test was found.
- No database migration rollback/upgrade test in the local suite.

# L. Technical Risks and Recommendations

1. **Persistent non-expiring token risk — HIGH operational.** Introduce token expiry or migrate to short-lived JWT/session cookies with refresh and explicit rotation.
2. **Distributed throttling risk — MEDIUM.** Configure a shared Redis/cache backend in production or use a WSGI-layer rate limiter; LocMem throttles may not work across multiple processes.
3. **Browser CORS risk — HIGH for frontend deployment.** Decide same-origin proxy or add CORS middleware and strict origin allowlists.
4. **Unbounded lists — MEDIUM/HIGH.** Add DRF pagination before production frontend use.
5. **Missing dashboards — HIGH product risk.** Add server-side summary endpoints rather than requiring frontend to fetch every order and aggregate.
6. **Missing reporting/export — scope risk.** Backend implementation is required before those frontend modules can work; do not add placeholder charts.
7. **Status transition API gaps — MEDIUM.** Confirm the exact business workflow for PENDING → CONFIRMED → PROCESSING and expose transitions explicitly if required.
8. **Payment workflow gaps — MEDIUM/HIGH.** Decide whether M-Pesa/COD collection and partial/refunded states require APIs and audit events.
9. **Integration gaps — HIGH if Shopify/WhatsApp are required.** Implement provider verification, idempotency, signing, retries and source-order deduplication.
10. **Rider assignment policy — MEDIUM.** Product owner should decide whether Vendor Admin or Dispatcher may assign within their vendor.
11. **SQLite production risk — MEDIUM/HIGH.** Validate concurrency and switch to a managed relational database for deployed multi-user use if required.
12. **Audit visibility — MEDIUM.** Store audit entries now, but add filtered read APIs with role restrictions and ordering for legal and operational traceability.
13. **Email delivery — MEDIUM.** Keep challenge issue atomic, verify SMTP in deployment, and consider generic email delivery retries/provider monitoring.
14. **Frontend state — MEDIUM.** Do not use role-only UI state for security; always consume backend 401/403 and current-user response.

# M. Recommended Frontend Development Sequence

1. **Foundation:** API client, token storage policy, current-user bootstrap, login, OTP verify/resend, logout, global loading/error/403/429 handling.
2. **Role shell:** protected routing and role-specific navigation for Super Admin, Vendor Admin, Dispatcher and Rider.
3. **Super Admin vendor management:** vendor list/detail/create/edit and vendor-admin assignment.
4. **User/rider management:** managed users, dispatchers and rider activation.
5. **Super Admin and Vendor order board:** list/search/filter/detail/edit/cancel/fulfilment.
6. **Rider assignment and rider app:** assignment UI if Super Admin remains the policy owner, plus assigned order and delivery update UI.
7. **Rider history:** integrate existing seven-day endpoint and make the time window explicit in UI.
8. **Vendor Admin dashboard:** show current vendor plus orders and dispatchers, but only after a summary endpoint is available.
9. **Reporting:** build once backend aggregation and date filters are ready.
10. **Exports:** build once server-side Excel/CSV endpoints exist.
11. **Integrations:** Shopify/WhatsApp UI and monitoring only after backend webhooks, sync, retry and error endpoints exist.

# N. Backend Tasks Before Frontend Integration

## Required before production-grade integration

- Add CORS policy or formal same-origin reverse-proxy contract.
- Add pagination to list endpoints, including riders/users/vendors/orders/history.
- Add/verify shared cache backend for throttles.
- Add token expiry/refresh or approve the existing persistent-token model and threat model.
- Configure production secret/hosts/database/email deployment settings outside source.
- Add HSTS/HTTPS and production cookie policy verification.
- Add OpenAPI schema and endpoint examples for frontend typing.

## Required for reported MVP dashboard modules

- Add dashboard summary endpoints for super-admin, vendor-admin and rider.
- Add status counts, date-range filters, vendor success/failure rates and rider performance totals.
- Add payment and fee totals with explicit paid/unpaid/partial/refunded semantics.
- Add order audit and user management audit list endpoints.
- Add direct password reset/invite and self-service password change endpoints if in scope.

## Required for integrations

- Add Shopify webhook/API ingestion and idempotency.
- Add WhatsApp webhook/provider integration and order parsing confirmation workflow.
- Add Android push notification/device registration if mobile app is in scope.

# O. Git and Project State

- Branch: `main`.
- HEAD commit: `657f664 Initial Easybox platform baseline`.
- Existing uncommitted work must be preserved:
  - Modified: `config/settings.py`, `orders/admin.py`, `orders/api/views.py`, `orders/models.py`, `orders/tests.py`, `users/admin.py`, `users/api/serializers.py`, `users/api/urls.py`, `users/api/views.py`, `users/models.py`, `users/tests.py`, `vendors/admin.py`, `vendors/api/serializers.py`.
  - Untracked: `integrations/`, `users/api/otp.py`, `users/api/tests.py`, `users/api/throttles.py`, `users/migrations/0003_emailloginotp.py`, `users/migrations/0004_usermanagementauditlog.py`.
- No existing staged changes were identified.
- The audit did not reset or discard these changes.

# P. Final Development Recommendation

## Is the existing backend sufficiently ready for frontend development?

**YES, for a staged core MVP frontend.** The authentication, role boundaries, vendor isolation, order CRUD/workflow, rider assignment/delivery and tests provide enough working backend surface for the first frontend release. It is **NOT yet production-ready for all requested logistics features**, and reporting, integrations, Excel export and dashboard aggregates need backend work.

## What should we build first?

Build the authentication shell and role-based navigation first, then implement:

1. Super Admin vendor and user/rider management.
2. Vendor Admin/Dispatcher order management.
3. Rider assigned-order and delivery update flow.

Do not build real analytics, Shopify, WhatsApp or Android modules in the first UI pass until matching backend APIs exist.

## Which existing components must remain unchanged?

Preserve and reuse:

- Custom `users.User` model and role values.
- Existing authentication and OTP flows.
- `vendor_id_for_user()` and `orders_visible_to()` isolation logic.
- Existing order status transition map and role restrictions.
- Existing audit model structures and transaction patterns.
- Existing uncommitted source changes and migrations, particularly OTP and audit-log additions.

Frontend should be a consumer of these contracts, not a rewrite or replacement.

## What backend work must be completed before frontend integration?

**Minimum production blockers:** CORS or proxy routing, pagination, cache/throttle deployment, token expiry/refresh decision, API schema, and production environment configuration.

**Feature blockers:** reporting and dashboard summary endpoints, Excel export, password reset/invite/self-service password change, audit read APIs, Shopify/WhatsApp workflows, and Android push/device integration if applicable. Product decisions are also needed for PENDING/CONFIRMED/PROCESSING transitions and whether Vendor Admin/Dispatcher may assign riders.

## What should the frontend architecture look like?

Use a typed, role-aware SPA or equivalent multi-page frontend with:

- A centralized authenticated API client and 401/403/429/error handling.
- One current-user session bootstrap and role guard.
- Separate Super Admin, Vendor Admin, Dispatcher and Rider route trees.
- Shared order, vendor, rider and audit domain components.
- Vendor isolation enforced on every data request by backend, with UI hiding unauthorized controls.
- Server-side search/filter/pagination; components designed for paginated and unpaginated list compatibility during migration.
- Separate reporting/export modules behind feature flags until APIs exist.
- No direct database access, no Shopify/WhatsApp provider secrets and no client-side authorization trust.

**Final recommendation:** Begin frontend foundation and the core operational screens now, in parallel with a small backend hardening sprint for CORS, pagination, API schema and dashboard endpoints. Do not present placeholder integrations or reports as implemented.

## Phase 1 completion addendum — 2026-11-27

This addendum supersedes earlier statements in this report that branch/store records, branch APIs, and branch-scoped Dispatcher access were missing. It records the current Phase 1 source state and executed local verification. It does not authorize or apply migrations.

### Implemented and verified in source

- Vendor Admins resolve to their vendor and retain vendor-wide branch and order access; Dispatcher access uses active branch assignments. Super Admin remains platform-wide. New orders require an active branch matching the order vendor; historical orders can remain branchless.
- `BranchDispatcherAssignment` records current assignment state, while `VendorConfigurationAuditLog` records separate `ASSIGNED` and `REVOKED` events with actor, branch, Dispatcher, action and timestamp. Reassignment reactivates the unique current row, but does not update existing audit events. A regression test exercises assignment → revocation → reassignment → revocation and reads the four events through the vendor audit API, reconstructing both periods from event timestamps.
- Vendor Admin user management and its role limits use the existing user model and APIs; no additional permission framework or table is introduced by this addendum.
- Frontend session changes clear TanStack Query cache; vendor query keys include user/vendor/role scope. Dispatcher branch data is cleared on access errors or when assignment polling reports a branch suspended or revoked.

### Executed verification

- Backend full suite: 134 tests passed after the history regression test was added.
- Django system checks: passed.
- `makemigrations --check --dry-run`: no model changes detected.
- Frontend full suite: 41 tests passed; production TypeScript/Vite build passed.
- PostgreSQL concurrency: **not verified**. This workstation has no `psql`, `pg_isready`, Docker/Podman runtime or PostgreSQL server tooling. SQLite tests do not establish row-lock behavior. Separate-connection tests for assignment/revocation, deactivation/promotion, branch suspension, concurrent order creation, staffing invariants and rollback remain a migration-approval blocker.

The Django test runner created and destroyed its temporary test database. The project SQLite database was not migrated or used for test writes. No production or development records were changed.

### Migration readiness status

**Not ready for migration approval.** Source and SQLite regression checks pass, and audit history is reconstructable without a new schema table. Migration readiness remains withheld until the required PostgreSQL concurrency exercise passes against a dedicated disposable PostgreSQL database and the final migration review is approved. The existing branch and nullable order-branch migrations remain unapplied.
