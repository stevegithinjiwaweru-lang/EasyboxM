# Easybox Riders Android App

Separate Android-first Expo application for Easybox delivery riders.

## Requirements

- Node.js 20+
- npm
- Expo/EAS CLI
- Android Studio or an Android physical device
- A running Easybox Django API

## Setup

```bash
cd rider-app
cp .env.example .env
npm install
npm run start
```

Edit `.env` and set `EXPO_PUBLIC_API_BASE_URL` to the Django `/api` origin reachable from the Android device. For a physical device, use the development computer's LAN IP (not `10.0.2.2`, which is Android emulator-only). Bind Django to `0.0.0.0`, permit the host in `DJANGO_ALLOWED_HOSTS`, and allow the port through the local firewall. Do not put secrets in `EXPO_PUBLIC_*` values.

The default `10.0.2.2` API origin is for local emulator development only. EAS builds fail configuration when `EXPO_PUBLIC_API_BASE_URL` is unset. Production builds additionally require HTTPS. The production API origin has not been supplied and must be configured by the Easybox deployment owner.

## Authentication

The app uses the existing `POST /api/auth/login/` phone/password endpoint and stores the DRF token in Expo SecureStore. The app calls `/api/auth/rider/profile/` and `/api/auth/rider/availability/` for rider-specific data. It does not register riders or alter account permissions.

## API

- `GET /api/orders/` — rider-visible assignments
- `GET /api/orders/<id>/` — assigned order detail
- `POST /api/orders/<id>/delivery-update/` — acceptance/pickup/transit/delivery/failure transition
- `GET /api/orders/rider-history/?days=30`
- `GET /api/orders/<id>/delivery-record/`
- `GET /api/orders/<id>/delivery-record/photo/`

## Android

The package identifier is `com.easybox.riders`. Preview and production profiles are in `eas.json`:

```bash
npx eas-cli login
npx eas-cli build:configure
EXPO_PUBLIC_API_BASE_URL=https://YOUR_APPROVED_EASYBOX_API_HOST/api npm run build:android:preview
EXPO_PUBLIC_API_BASE_URL=https://YOUR_APPROVED_EASYBOX_API_HOST/api npm run build:android:production
```

Preview and development profiles create installable APKs for sideloading. Production currently creates an Android App Bundle for Play Store distribution. The build operator must sign in to the Easybox EAS organization and configure project credentials. Never commit signing keys or production credentials.

For LAN-based development, replace the API origin in `.env.example` with the development host IP, run Django with a LAN-reachable bind address, and build/install the preview APK using that same API origin. The Android phone and API host must be able to reach each other. Use an approved HTTPS test backend for EAS preview builds when possible.

## Validation

```bash
npm run typecheck
npm test
npm run android
```

Backend migrations must be reviewed and applied by an authorized operator in the Django deployment environment. The app must not be installed against a backend that has not applied the migration files.
