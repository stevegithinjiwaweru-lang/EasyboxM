# Easybox Riders — Phase 2 Technical Review

## Review result

The app source and API integration are present, but it is **not ready for an end-to-end physical-device delivery test yet**. An approved reachable test API origin, EAS account/project access, reviewed and applied rider migrations in the target environment, and verified persistent proof storage are blockers. No APK was built, and no migration or database change was made during this review.

The working tree contained extensive unrelated, uncommitted Easybox changes before this review. They were preserved.

## Confirmed in code and test coverage

- Phone/password authentication uses the existing `/api/auth/login/`; backend tests cover rider login.
- Tokens are stored with Expo SecureStore. Network loss during restored-session lookup no longer deletes a valid saved token; authentication failures clear it.
- Assigned-order listing and detail reuse existing endpoints scoped to `rider=request.user`.
- Multi-vendor assignments are grouped by vendor in the rider app.
- Availability has rider-scoped profile and patch endpoints; vendor summary includes availability for currently assigned riders.
- Acceptance, pickup, in-transit, delivered and failed transitions are validated by the backend. Accepted orders are included in active delivery summary counts.
- Delivery completion requires a photograph; proof and failure records are attached to a single order and rider. Proof metadata and image retrieval are authenticated and rider-scoped.
- Failure reasons and the required “Other” explanation are validated server-side.
- Call, WhatsApp and address-to-Maps actions are wired from order details.
- History uses the rider-only history endpoint and supports local date, vendor and outcome filters.
- Expo SDK/native dependency checks pass; official logo asset matches the portal logo byte-for-byte.

## Incomplete or unverified

- No React Native screen/integration tests exist; current mobile Jest suite covers only two order helper functions. Login, routing, session expiry, image upload and native permissions have not been tested on-device.
- Push notifications are not implemented end-to-end: there is no device-token registration or backend delivery path.
- Offline mode shows connectivity and retains React Query’s in-memory data only; there is no durable order cache or queued/retried delivery mutation.
- GPS capture is foreground-only and optional. The existing order schema has no destination coordinates or road-routing service; navigation searches by address. No road distance is presented.
- Signature capture and order-item display are absent because no app/backend support is wired for them.
- Cancelled assignments are excluded from the app’s active list and are not given a dedicated cancellation/inactive feed or notification.
- The order detail screen labels `created_at` as assignment time; the backend does not expose a distinct assignment timestamp.
- The availability message says “not receiving new assignments”, but the backend rider-assignment serializer does not exclude unavailable riders. A dispatcher can still assign an unavailable rider.
- Dashboard count cards are incomplete: the “Pending” total includes picked-up and in-transit orders, and separate picked-up/in-transit counts are calculated but not displayed.
- The dispatcher dashboard aggregates accepted/picked-up deliveries, but the “Out for Delivery” route filter still selects only `IN_TRANSIT`; accepted and picked-up orders are not shown by that drill-down.
- Failed-delivery UI has no supporting-photo capture.
- Rider profile photograph, rider ID, support contacts and configured privacy/support content are not available in the current API.
- The API does not expose item data, customer coordinates or a routing distance.
- Django `MEDIA_ROOT` is currently unset (`''`), so proof files use relative paths from the process working directory. Persistent/private production storage must be configured and tested before real evidence uploads.
- Dispatcher portal state is served through existing order/dashboard summaries, but an actual dispatcher browser session has not been exercised against a rider device.

## API review

Mobile API calls and server behavior:

- `POST /api/auth/login/`: existing phone/password token authentication; rider login covered in backend tests.
- `POST /api/auth/logout/`: revokes the DRF token.
- `GET /api/auth/rider/profile/`, `PATCH /api/auth/rider/availability/`: new rider-only endpoints.
- `GET /api/orders/`, `GET /api/orders/<id>/`: existing list/detail, rider queries are constrained to the authenticated rider’s orders.
- `POST /api/orders/<id>/delivery-update/`: existing rider-only update endpoint; new status/proof fields use its validated transaction and audit log.
- `GET /api/orders/rider-history/?days=30`: rider-only history, with capped date window/filter support.
- `GET /api/orders/<id>/delivery-record/` and `/photo/`: new rider-scoped proof reads.

Backend tests confirm phone/password rider login, own-order isolation, status workflow, profile/availability permission checks, photo-required completion, evidence record retrieval, and history access. Existing vendor/branch restrictions remain in the order list/detail querysets. Test results are not a substitute for testing the live deployment’s migrations, storage and dispatcher portal.

## Migration impact — proposed, not applied

- `users/migrations/0005_user_is_available.py` adds `User.is_available BOOLEAN NOT NULL DEFAULT FALSE`. Existing users receive `false`; existing account fields and tokens are not changed. SQLite implements this additive field by rebuilding/copying the user table; the reviewed SQL copies existing columns and supplies `0` for the new field.
- `orders/migrations/0004_alter_order_status_riderdeliveryrecord.py` updates the `Order.status` choices to include `ACCEPTED` (SQL is a no-op because choices are application metadata, with no column type/length change) and creates a new delivery-record table. It does not rewrite existing orders. The one-to-one order relation limits each order to one record and `PROTECT` prevents deleting orders/riders that have evidence records.
- `orders/migrations/0005_riderdeliveryrecord_photo_storage.py` changes only the serialized storage callable for `RiderDeliveryRecord.photo`. PostgreSQL SQL generation for this operation is empty (no database-column or row effect). SQLite's schema editor instead rebuilds the table and copies all existing columns/rows; this is relevant to local SQLite deployments and is not the expected Railway PostgreSQL behavior. It depends on `orders.0004`, which remains pending locally.
- `RiderDeliveryRecord.photo` stores a relative path under `delivery_proofs/YYYY/MM/`; the migration does not configure a persistent/private storage service.

### Dependency and applied-status verification

Read-only `showmigrations users orders --plan` was run against this checkout's configured SQLite database (`db.sqlite3`); no migration command that changes schema or data was run.

- `users.0005_user_is_available` directly depends on `users.0004_usermanagementauditlog`. The complete local `users` chain `0001` through `0004` is marked applied; `0005` is pending.
- `orders.0004_alter_order_status_riderdeliveryrecord` directly depends on `orders.0003_order_branch` and `migrations.swappable_dependency(settings.AUTH_USER_MODEL)`, which resolves to the initial `users.0001_initial` migration in this project. The `orders` chain `0001` through `0003` is marked applied; `0004` and `0005` are pending.
- The transitive order prerequisites are `orders.0001` → `orders.0002` → `orders.0003`, with `orders.0001` depending on `vendors.0001`, `orders.0002` depending on `orders.0001`, and `orders.0003` depending on `orders.0002` and `vendors.0005`. The local plan marks those vendor migrations through `0005`, along with the user/order prerequisites, applied.
- `users.0005` and `orders.0004` are separate migration leaves; neither is a prerequisite of the other. The checked-out source includes earlier uncommitted migrations. The target server's actual migration history is unknown and must be checked there independently before any approved rollout.

### Can the app run against the current backend database without these migrations?

**No—not as a functioning rider app against this checkout's current database.** The checked-out backend source has the rider endpoints, but its user model and delivery API expect schema objects these two pending migrations create. The rider profile/availability and dispatcher-summary code reads `User.is_available`; without `users.0005`, those database queries can fail with a missing-column error. Delivery completion/evidence reads and writes `RiderDeliveryRecord`; without `orders.0004`, those operations can fail because its table does not exist. The existing phone/password login endpoint may still authenticate and issue a token, but that is not sufficient for app startup and delivery operations. No migration bypass or fallback should be used. The deployment owner must review and authorize applying the migrations in the intended environment before an end-to-end rider test.

## Proof-of-delivery storage

The local filesystem remains the development default, but delivery photos now use a dedicated Django storage alias. Production must set `DELIVERY_PROOF_STORAGE_BACKEND=s3` and `DELIVERY_PROOF_BUCKET_NAME`, `DELIVERY_PROOF_ENDPOINT_URL` (HTTPS), `DELIVERY_PROOF_REGION`, `DELIVERY_PROOF_ACCESS_KEY_ID`, and `DELIVERY_PROOF_SECRET_ACCESS_KEY` as Railway service variables/secrets, mapped from the Railway Bucket's S3 connection values. Global default file storage remains separate to avoid changing vendor-logo storage. Dependencies are pinned in [requirements.txt](../requirements.txt) to `django-storages[s3]==1.14.6` and `boto3==1.42.97`.

The delivery photo endpoint continues to enforce active rider role and record ownership. It streams the photo through Django and marks the response private/non-cacheable with `X-Content-Type-Options: nosniff`; content type is detected from the image data. The Railway Bucket must remain private. Persistent storage configuration has not been supplied or exercised against Railway, and existing deployed photo files have not been inventoried or copied.

Binding the dedicated storage callable to `RiderDeliveryRecord.photo` produced [0005_riderdeliveryrecord_photo_storage.py](../orders/migrations/0005_riderdeliveryrecord_photo_storage.py), an `AlterField` migration for storage state only. It has not been applied. PostgreSQL generates no DDL for it; the local SQLite SQL preview does a table rebuild while copying all existing row values, so do not treat that SQL preview as the Railway production SQL. Existing rows retain their relative photo names, but their file bytes must be copied to matching Bucket keys before switching production reads. See the environment example in [`.env.example`](../.env.example).

## Android build preparation

- Display name: `Easybox Riders`
- Android package: `com.easybox.riders`
- App icon and splash: official Easybox logo copied from the portal, digest verified equal.
- Camera and foreground coarse/fine location are declared; microphone permission is disabled/blocked.
- Secure token storage: Expo SecureStore.
- Preview/development EAS profiles emit APKs; production emits an AAB.
- Expo Doctor: 18/18 checks passed; `expo install --check` passed.
- Android Studio/SDK: not found/configured (`ANDROID_HOME` and `ANDROID_SDK_ROOT` unset; no `adb` on PATH). ADB bundled in MacDroid was checked; no connected device was reported.
- EAS CLI runs through `npx`, but `eas whoami` returned `Not logged in`.
- API URL: `.env.example` shows the LAN-address shape for local device development. No approved test or production API address has been supplied. EAS builds fail configuration without `EXPO_PUBLIC_API_BASE_URL`; production additionally requires HTTPS. Use a host reachable from the Android phone/build target, not the emulator-only `10.0.2.2` address.
- EAS project setup: the app config has no EAS `owner` or `extra.eas.projectId` yet. An authorized Easybox EAS organization member must authenticate (`npx eas-cli login`), link/create the app's EAS project and record its project ID, then configure Android signing credentials through EAS. Signing secrets must remain in EAS's credential service or an approved secret manager, not source control or public Expo environment variables.
- No APK has been generated.

## Tests and checks run

- `manage.py check`: passed.
- Rider/auth backend suite: 95 tests passed before the Railway storage work.
- Complete orders backend suite: 53 tests passed after the storage integration; proof response and permission regression tests are included.
- Proof upload/retrieval, actual image content-type, cache headers, and owner/non-owner permission tests passed after the final response change.
- Mobile `tsc --noEmit`: passed.
- Mobile Jest: 2 passed.
- Expo Doctor: 18/18 passed.
- Expo SDK dependency check: passed.
- Existing frontend production build: passed.
- Migration SQL was inspected with SQLite `sqlmigrate` and PostgreSQL offline SQL generation; local migration status and dependency plan were read without applying migrations or changing the database.

## Real-device test plan

Prerequisites: authorized existing rider account; approved reachable API host; required migrations reviewed/applied by the deployment owner; proof-media storage verified; EAS access or Android SDK configured.

1. Install preview APK on Android and sign in with rider phone/password.
2. Dispatcher assigns an eligible, non-external order to that rider.
3. Confirm only that rider’s orders appear, including assignments from more than one vendor when applicable.
4. Open order; verify vendor, branch, customer, phone, address and instructions; test call, WhatsApp and Maps.
5. Accept assignment; confirm status and dispatcher view.
6. Confirm pickup; confirm dispatcher view.
7. Start delivery; confirm dispatcher view.
8. Capture delivery photo and optional location; submit. Verify server success, stored evidence and delivered status in the dispatcher portal.
9. Verify delivery appears in history and is not editable.
10. Repeat with a separate order as failed: test predefined reason and “Other” validation; submit and verify failure record/order status in dispatcher portal.
11. Repeat network interruption during list refresh and proof submission; verify the app never presents an unconfirmed submission as delivered.

## Remaining blockers

### Required to generate an installable preview APK

1. **API address/configuration:** obtain the Easybox-approved test API base URL ending in `/api`; provide it to the build as `EXPO_PUBLIC_API_BASE_URL`. EAS configuration fails without it. For a usable test build, the host must be reachable by the phone; production builds require HTTPS.
2. **EAS authentication/project:** an authorized Easybox EAS account must log in; initialize/link the app to an Easybox-owned EAS project (project ID is absent from current config) and configure Android signing credentials without committing secrets.
3. **Successful EAS build:** run the preview APK build and verify EAS completes successfully and provides an `.apk`. No package currently exists.

Android Studio/SDK is not available in this environment, so local Gradle/APK generation is not presently configured. EAS is the available documented build route, but it is blocked by items 1 and 2. A connected physical Android device is required for installation and end-to-end verification, but not for EAS to generate the APK.

### Required before a working end-to-end rider test

1. **Backend schema:** deployment owner must review the exact two migration files and dependency chain, verify migration status on the target backend, and explicitly authorize applying them there. This review did not apply them; the local database shows both pending. Without them, the current rider app cannot fully operate against this checkout's current backend database.
2. **Evidence persistence/privacy:** configure and test private durable media storage as described above before uploading real delivery photos.
3. **Physical test access:** provide an authorized existing rider account, dispatcher test account, and network allow-list/access for the phone to reach the approved test API.

## Next actions after blockers are cleared

1. After the APK-generation blockers are cleared, build an APK with:

   ```bash
   cd rider-app
   npx eas-cli login
   npx eas-cli build:configure
   EXPO_PUBLIC_API_BASE_URL=https://YOUR_APPROVED_TEST_API_HOST/api npm run build:android:preview
   ```

2. After backend schema and storage blockers are also cleared, download/install the generated APK and execute the real-device delivery plan with the test rider and dispatcher.
