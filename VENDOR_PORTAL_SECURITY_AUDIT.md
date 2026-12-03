# Easybox MVP Vendor Portal
## Security, Integration & Configuration Audit

**Repository:** `/Users/stevegwaweru/Desktop/easyboxmvp`  
**Audit date:** 2026-11-24  
**Scope:** Current uncommitted Vendor Portal implementation and related Django/React APIs.  
**Method:** Read-only source review plus the requested local regression commands. No files were reset, deleted, committed, or migrated against the development database.

## 1. Executive summary

The Vendor Portal implementation is functionally integrated with the existing Django/DRF and React/Vite application. The current source contains explicit hostname-to-vendor mapping, authenticated role routing, vendor-scoped order/user queries, OTP authentication, audit models, and responsive vendor/dispatcher pages.

No confirmed exploitable vulnerability was identified by the read-only security review of the current changes. The tenant boundary is implemented in backend querysets and permission checks rather than frontend filtering alone.

The platform is **not yet production-ready for external vendor onboarding** because operational configuration, integration configuration, notification configuration, production proxy/TLS verification, and several vendor-facing configuration controls are incomplete or unverified. These gaps should be treated as release blockers for those capabilities, not as evidence that the existing order portal is unsafe.

## 2. Existing architecture

### Backend

- Django and Django REST Framework.
- User roles: `SUPER_ADMIN`, `VENDOR_ADMIN`, `DISPATCHER`, `RIDER`.
- Vendor records include status, logo, administrator association, and registered hostname.
- Orders retain vendor ownership, creator, rider, source, status, payment fields, delivery fields, and historical timestamps.
- Token-based authentication is used by the frontend API client.
- Email login for administrative roles uses OTP challenges with expiry, attempt limits, resend cooldown, and throttling.
- Audit models exist for selected user-management and order-management changes.
- Integrations app exists as scaffolding only.

### Frontend

- React, TypeScript, Vite, Tailwind CSS, TanStack Query, Axios, Lucide, Recharts.
- Existing Super Admin routes remain under `AppShell`.
- Vendor Admin and Dispatcher routes use `VendorPortalShell`.
- Vendor branding is resolved from the browser hostname through `/api/vendors/resolve-host/`.
- Loading, retry, empty, and error states are present across the main portal screens.

## 3. Files and areas inspected

- Authentication and permissions:
  - [users/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/serializers.py)
  - [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py)
  - [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py)
  - [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py)
  - [users/api/throttles.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/throttles.py)
  - [frontend/src/auth/AuthContext.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/auth/AuthContext.tsx)
  - [frontend/src/lib/apiClient.ts](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/lib/apiClient.ts)
- Tenancy and vendor configuration:
  - [vendors/tenancy.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/tenancy.py)
  - [vendors/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/models.py)
  - [vendors/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/views.py)
  - [vendors/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/api/serializers.py)
  - [vendors/admin.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/admin.py)
- Orders and reporting:
  - [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py)
  - [orders/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/views.py)
  - [orders/api/serializers.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/serializers.py)
  - [orders/api/urls.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/api/urls.py)
- Frontend routing and portal:
  - [frontend/src/App.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/App.tsx)
  - [frontend/src/components/layout/VendorPortalShell.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/components/layout/VendorPortalShell.tsx)
  - [frontend/src/lib/tenant.ts](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/lib/tenant.ts)
  - [frontend/src/pages/VendorDashboard.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/pages/VendorDashboard.tsx)
  - [frontend/src/pages/VendorOrders.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/pages/VendorOrders.tsx)
- Configuration and integrations:
  - [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py)
  - [config/urls.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/urls.py)
  - [integrations/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/models.py)
  - [integrations/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/views.py)
  - [.env.example](/Users/stevegwaweru/Desktop/easyboxmvp/.env.example)
- Tests:
  - [vendors/tests.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/tests.py)
  - [orders/tests.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/tests.py)
  - [users/api/tests.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/tests.py)
  - [frontend/src/test/vendor-portal.test.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/test/vendor-portal.test.tsx)

## 4. Tenant security findings

### COMPLETE — Explicit hostname resolution

**Evidence:** [vendors/tenancy.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/tenancy.py) resolves only registered hostnames and rejects unknown tenant hostnames. The vendor branding endpoint is intentionally public but does not accept a vendor ID from the browser.

**Impact:** Prevents arbitrary frontend-supplied vendor selection for hostname-based branding.

**Status:** Complete for the implemented hostname mapping. Production DNS, reverse proxy, TLS, and `ALLOWED_HOSTS` values remain deployment responsibilities.

### COMPLETE — Backend vendor scoping

**Evidence:** [users/api/permissions.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/permissions.py) derives the active vendor from authenticated membership. Order, team, summary, activity, and vendor APIs use authenticated-role/vendor scoping.

**Impact:** Vendor users cannot obtain another vendor's operational data by changing query parameters or object IDs through the reviewed paths.

**Status:** Complete for reviewed APIs; maintain regression tests whenever new endpoints are introduced.

### COMPLETE — Host/user mismatch protection

**Evidence:** Host-bound requests are checked against the authenticated user's vendor membership in [vendors/tenancy.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/tenancy.py) and the active-user permission path.

**Impact:** A user assigned to Vendor A cannot use Vendor B's registered host to access tenant operations.

**Status:** Complete in source and covered by tenant tests.

### LOW — Tenant boundary is not live-deployment verified

**Evidence:** [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py) and [frontend/vite.config.ts](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/vite.config.ts) provide local host support, but the deployed reverse proxy, forwarded-host behavior, TLS enforcement, HSTS, and production `ALLOWED_HOSTS` were not available for inspection.

**Business impact:** A misconfigured edge proxy could undermine the assumptions used by hostname-based tenancy.

**Recommendation:** Add deployment-level tests for forwarded host handling, TLS-only access, allowed host allowlisting, and tenant DNS routing before production launch.

## 5. Authentication and authorization findings

### COMPLETE — Role-separated routing

**Evidence:** [frontend/src/App.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/App.tsx) protects Super Admin, Vendor Admin, Dispatcher, and Rider route groups separately. Role redirects are derived from authenticated user data.

### COMPLETE — OTP controls

**Evidence:** [users/api/otp.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/otp.py) implements hashed OTP storage, expiry, attempt limits, and resend controls. [users/api/throttles.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/throttles.py) provides authentication throttling.

### MEDIUM — Browser bearer-token exposure

**Evidence:** [frontend/src/lib/apiClient.ts](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/lib/apiClient.ts) and [frontend/src/auth/AuthContext.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/auth/AuthContext.tsx) persist API tokens in `localStorage`.

**Business impact:** Any successful XSS in the frontend origin could read the bearer token and replay it.

**Confidence:** 8/10.

**Recommendation:** Conduct a dedicated XSS review and evaluate short-lived access tokens with refresh tokens in secure, HttpOnly cookies. Do not change this architecture without a migration plan covering mobile/rider clients and existing sessions.

### MEDIUM — Authentication audit coverage is incomplete

**Evidence:** Audit models cover selected user-management and order actions in [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py) and [orders/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/orders/models.py), but no complete authentication-event audit stream was verified.

**Business impact:** Login failures, OTP abuse, logout, token reuse, and account lockout investigations may lack a durable event trail.

**Recommendation:** Define and implement audit events for login success/failure, OTP issue/verify/resend/failure, logout, password changes, and account status changes.

## 6. Vendor Configuration assessment

| Capability | Status | Evidence / gap |
|---|---|---|
| Business identity and logo | PARTIAL | Existing Vendor fields and Super Admin management exist. Vendor self-service editing and logo upload remain restricted by the current permission model. |
| Vendor status | COMPLETE | Status values include pending, active, suspended, inactive, and archived; inactive vendors are blocked from normal operations. |
| Hostname registration | PARTIAL | Unique hostname field and resolver exist. Activation/deactivation workflow and explicit hostname-management UI need a dedicated Super Admin configuration surface. |
| Duplicate hostname prevention | COMPLETE | Database uniqueness and serializer validation protect duplicate registration. |
| Operating hours/days | MISSING | No verified model, serializer, API, or UI. |
| Delivery service areas | PARTIAL | Existing operating-area text is displayed, but structured service-area rules were not verified. |
| Branch/store details | MISSING | No verified branch/store model or API. |
| Order acceptance settings | MISSING | No verified per-vendor acceptance configuration. |
| Fulfilment rules | PARTIAL | Existing lifecycle actions are available; configurable per-vendor rules are not implemented. |
| Dispatcher management | COMPLETE/PARTIAL | Vendor Admin UI and scoped APIs exist; broader invitation, password reset, and account policy workflows need product definition. |
| Shopify integration | MISSING | [integrations/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/models.py) and [integrations/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/views.py) are scaffolding. |
| Webhooks and sync status | MISSING | No verified webhook endpoint, signature validation, sync job, retry state, or integration log. |
| Notifications | MISSING | [frontend/src/pages/PortalNotice.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/pages/PortalNotice.tsx) explicitly reports that no notification feed exists. |
| Rider ownership | COMPLETE | Riders remain centrally managed; vendor activity is read-only and scoped to vendor operations. |
| Vendor report export | PARTIAL | Tenant-isolated reporting exists; vendor export is not exposed by the current backend. |

## 7. Role and permission matrix

| Capability | Super Admin | Vendor Admin | Dispatcher | Rider |
|---|---:|---:|---:|---:|
| View all vendors | Yes | No | No | No |
| Configure vendor identity/status | Yes | View own | No | No |
| Register/assign hostnames | Yes | No | No | No |
| View own branding | Yes | Yes | Yes | N/A |
| Manage own dispatchers | Yes | Yes | No | No |
| Manage Vendor Admins | Yes | No | No | No |
| Create Super Admins | Existing admin controls only | No | No | No |
| View own orders | Yes, all vendors | Yes | Yes | Assigned orders |
| View another vendor's orders | Yes | No | No | No |
| Create manual orders | Yes | Yes | Yes | No |
| Edit permitted order fields | Yes | Yes | Yes | Delivery fields only where allowed |
| Cancel orders | Yes | Yes where lifecycle permits | Yes where lifecycle permits | No |
| Submit fulfilment | Yes | Yes | Yes | No |
| View order activity | Yes | Own vendor | Own vendor | Assigned order |
| Manage Easybox riders | Yes | No | No | No |
| View vendor-scoped rider activity | Yes | Own vendor | Operationally relevant own vendor data | Own assignments |
| View cross-vendor rider performance | Yes | No | No | No |
| View vendor reports | Yes | Own vendor | Own vendor operational data | No |
| Export reports | Super Admin endpoint | Not currently exposed | No | No |
| Configure integrations | Yes, when implemented | Not implemented | No | No |
| Configure notifications | Yes, when implemented | Not implemented | No | No |
| Access Super Admin APIs | Yes | No | No | No |
| Historical order access | Yes | Own vendor | Own vendor | Assigned/history permitted by endpoint |

## 8. API integration assessment

### Integrated

- Authentication, OTP verification, current-user lookup, logout.
- Hostname branding resolution.
- Vendor-scoped dashboard summary.
- Vendor-scoped order listing, detail, activity, editing, cancellation, and fulfilment actions.
- Manual order creation.
- Vendor team listing and dispatcher management.
- Vendor profile retrieval.
- Vendor reporting and rider activity.

### Partial

- Frontend route protection is correct but must remain secondary to backend authorization.
- Vendor profile is primarily read-only because the existing backend does not authorize vendor branding writes.
- Vendor order history uses existing order APIs rather than a separate history model, which preserves records but requires careful lifecycle filtering.
- Dispatcher navigation is separate, but some destinations reuse the general vendor order component and should receive a dedicated UX pass before high-volume operations.

### Missing

- Shopify credentials, OAuth/install flow, webhook verification, synchronization, retries, and integration logs.
- WhatsApp ingestion.
- Structured notification APIs and unread state.
- Structured operating hours, branches, service areas, and order acceptance rules.
- Vendor-specific export endpoint.

## 9. Frontend assessment

### COMPLETE

- Responsive Vendor Admin and Dispatcher shells.
- Protected role routes.
- Real API-backed dashboard values.
- Search/filter/pagination for order views.
- Loading, error, empty, retry, and success/error notification patterns.
- Explicit capability messaging instead of fake notification or integration data.

### PARTIAL

- [frontend/src/pages/PortalNotice.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/pages/PortalNotice.tsx) is intentionally a capability notice for unsupported settings, notifications, and profile areas.
- Branding colors are not vendor-configurable because the Vendor model has no theme-color fields.
- Vendor login branding depends on a registered hostname; existing database vendors still require hostname assignment.

## 10. Regression test results

Executed on 2026-11-24:

| Command | Result |
|---|---|
| `DJANGO_DEBUG=true venv/bin/python manage.py check` | PASSED |
| `DJANGO_DEBUG=true venv/bin/python manage.py makemigrations --check --dry-run` | PASSED — no changes detected |
| `DJANGO_DEBUG=true venv/bin/python manage.py test` | PASSED — 95 tests |
| `cd frontend && npm test` | PASSED — 24 tests |
| `cd frontend && npm run build` | PASSED |
| `git diff --check` | PASSED |

The Django test output includes expected mocked SMTP exception tracebacks from OTP failure-path tests; the suite still completed successfully.

## 11. Security vulnerabilities and risk classification

| # | Severity | Finding | Affected files | Business impact | Status |
|---:|---|---|---|---|---|
| 1 | CRITICAL | No confirmed critical vulnerability in the reviewed source | Reviewed backend and frontend security surfaces | No confirmed immediate data-exposure or privilege-escalation exploit was found | COMPLETE for source review |
| 2 | HIGH | No confirmed high-severity vulnerability in the reviewed source | Reviewed tenant and object-scope paths | Tenant boundaries are implemented in backend code and regression-tested | COMPLETE for source review |
| 3 | MEDIUM | Bearer tokens stored in localStorage | [frontend/src/lib/apiClient.ts](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/lib/apiClient.ts), [frontend/src/auth/AuthContext.tsx](/Users/stevegwaweru/Desktop/easyboxmvp/frontend/src/auth/AuthContext.tsx) | Token theft impact if an XSS issue exists | Requires separate XSS/token migration decision |
| 4 | MEDIUM | Authentication events are not comprehensively audited | [users/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/models.py), [users/api/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/users/api/views.py) | Reduced incident investigation and abuse detection | Missing |
| 5 | LOW | Production edge and proxy controls unverified | [config/settings.py](/Users/stevegwaweru/Desktop/easyboxmvp/config/settings.py), deployment configuration outside repository | Host-header or transport mistakes could invalidate tenant assumptions | Deployment verification required |
| 6 | LOW | Integration scaffolding could be mistaken for an operational feature | [integrations/models.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/models.py), [integrations/views.py](/Users/stevegwaweru/Desktop/easyboxmvp/integrations/views.py) | Operators may expect Shopify/webhook functionality that does not exist | Clearly incomplete; do not enable |

## 12. Database and migration considerations

- The vendor hostname field is persisted through [vendors/migrations/0002_register_vendor_hostname.py](/Users/stevegwaweru/Desktop/easyboxmvp/vendors/migrations/0002_register_vendor_hostname.py).
- Hostnames are nullable for existing vendors, so current records require an explicit Super Admin/admin assignment before branded subdomain login works.
- No migration drift was detected.
- No duplicate order, vendor, rider, user, or history model was introduced.
- Historical delivery records remain attached to orders when riders/users are deactivated.
- Future operational configuration should use explicit typed models or JSON fields with migrations; do not overload free-form text fields for security-sensitive rules.

## 13. Production-readiness assessment

**Overall classification: PARTIALLY READY.**

Ready for controlled internal testing:

- Tenant-aware authentication and role routing.
- Vendor dashboard and order operations.
- Scoped vendor/dispatcher access.
- Existing Super Admin portal regression coverage.

Not ready for external production onboarding:

- Production hostname/DNS/TLS/proxy verification.
- Central vendor configuration UI for operating rules.
- Shopify/WhatsApp integrations.
- Notifications.
- Structured branch/service-area/order-acceptance configuration.
- Authentication event monitoring and stronger audit retention policy.
- Decision on browser token storage.

## 14. Prioritized implementation roadmap

### P0 — Before external vendor onboarding

1. Verify production DNS, reverse proxy forwarded-host behavior, TLS-only access, HSTS, and `ALLOWED_HOSTS`.
2. Add end-to-end deployment tests for Vendor A/Vendor B host and object-ID isolation.
3. Add authentication-event audit records and operational alerting.
4. Create a Super Admin Vendor Configuration UI for hostname registration, activation, vendor status, identity, logo, and contact details.
5. Add explicit hostname lifecycle rules and administrative confirmation for reassignment.

### P1 — Required vendor operations

1. Add structured operating hours and operating days.
2. Add structured service areas and branch/store records.
3. Add vendor order-acceptance and fulfilment-rule configuration.
4. Define dispatcher invitation/password-reset/account-policy workflows.
5. Add tenant-scoped export only after authorization and CSV-injection protections are specified.

### P2 — Integrations and notifications

1. Design encrypted integration-secret storage with secrets never returned by serializers.
2. Implement Shopify OAuth/credentials, signed webhooks, tenant binding, replay protection, sync state, retries, and integration logs.
3. Define WhatsApp/manual order ingestion and audit behavior.
4. Add notification models, delivery channels, unread state, retry behavior, and vendor-scoped access.

### P3 — Security hardening

1. Perform a dedicated frontend XSS review.
2. Evaluate HttpOnly refresh-token architecture and session revocation.
3. Add immutable or append-only audit retention for security-sensitive events.
4. Add production dependency, container, secret-scanning, and DAST checks to CI.

## 15. Audit conclusion

The current Vendor Portal is a sound foundation and the requested regression checks pass. The reviewed implementation does not show a confirmed exploitable tenant-isolation vulnerability. The next development stage should focus on centrally configurable vendor operations and production integration controls rather than rebuilding the existing order portal.

No application features were implemented during this audit stage, and no commit was created.

## Phase 1 security status addendum — 2026-11-27

This addendum updates the earlier audit for the implemented branch foundation, corrected Vendor Admin access model, Vendor Admin user management, and frontend tenant cache isolation. Earlier capability tables describing branches or team management as wholly missing are historical findings and should not be read as the current Phase 1 status.

### Current Phase 1 evidence

- Backend APIs scope Vendor Admins to their own vendor, Dispatchers to active assignments, and Super Admins platform-wide. User management rejects Vendor Admin Super Admin creation/promotion and cross-vendor user operations. Order creation validates active branch/vendor correspondence and rechecks Dispatcher assignment within a transaction.
- Existing test coverage exercises cross-vendor and branch ID denial, revocation, reassignment access, branchless historical orders, vendor-wide Vendor Admin visibility, Dispatcher deactivation safeguards, role protections, Rider workflows and order lifecycle behavior.
- Assignment history is represented by an active assignment row plus separate audit events. A backend regression test confirms the assignment → revocation → reassignment → revocation sequence produces four queryable audit events with actor and branch/Dispatcher identifiers. The current row is reactivated, so its mutable timestamps describe its latest state; prior periods must be reconstructed from audit events.
- Frontend cache clearing is wired to logout, account transitions and unauthorized-session invalidation. Tenant query keys include authenticated user, vendor and role. Dispatcher branch data is removed when access fails or polling reports the branch unavailable. Detection while idle is bounded by the five-second poll or window-focus refresh, not server push.

### Verification and limitations

- Backend: 134 tests passed; Django system checks passed; `makemigrations --check --dry-run` reported no changes. Frontend: 41 tests passed and the production build passed, including account-scope, unauthorized-session, branch-revocation, suspension, and branch-scoped 403 event coverage.
- PostgreSQL concurrent transactions were not executed because PostgreSQL client/server tooling and a container runtime are unavailable in this environment. SQLite results are not evidence of PostgreSQL locking correctness. This remains an explicit acceptance blocker.
- No real database migration or record update was performed. Django's test runner used a temporary test database and destroyed it afterward.
- The source tests support the findings above; production proxy/TLS configuration and live deployment behavior remain source-inspection-only. The frontend remains supplementary; server-side authorization is authoritative.

**Current Phase 1 decision: NOT READY FOR MIGRATION.** Concurrency acceptance criteria must be verified using separate PostgreSQL connections and a dedicated disposable database before migration approval. The current audit event architecture and regression test do not indicate a need for a new assignment-history schema.
