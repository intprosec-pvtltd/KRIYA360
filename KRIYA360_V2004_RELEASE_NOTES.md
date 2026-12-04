# KRIYA360 | Version 2004 — source update and acceptance guide

Baseline: 52a71f366ef5b6ffedeae4fc3135bdd4abe19071 (uploaded source archive). This is a complete source snapshot, not a signed APK or a production-certified release. No production database, GitHub repository or Render configuration was changed.

## Approved requirements and verification

| Requirement | Implementation / remaining acceptance check |
|---|---|
| 1. Account selection | Persist role and restore role-specific sessions; switch role explicitly. Verify cold launch, logout, switch and expired tokens on Android. |
| 2. Driver discovery | Add eligibility diagnostics, availability/location refresh and pickup filtering; keep approval, licence, shift, consent, freshness, distance and assignment rules. Test two devices with a verified on-duty driver. |
| 3. Recovery | Validate input, add resend cooldown and authenticated configuration diagnostics; OTP security retained. Real Twilio and Mailjet delivery require Render configuration. |
| 4. Merchant header/navigation | Compact branded header and role navigation; verify smaller devices. |
| 5. Drivers | Improved search and eligibility/empty states; test GPS and vehicle filters. |
| 6. Pickup | Structured pickup summary, filters and validation; test actual request/accept workflow. |
| 7. Deliveries | Status summaries, filters and improved layout; verify status transitions. |
| 8. Stores | Compact store status/actions and sync information; test real connection and sync. |
| 9. Shopify order details | Read authorized line items (first 10 per order), totals, currency and payment status; basic-summary fallback for rejected extended query. Existing sync limits retained. Test actual store. |
| 10. Profile | Improved layout and account actions; verify on phone. |
| 11. Loading | Stable loading presentation, refresh guards; test slow network. |
| 12. Notifications | Merchant notification endpoint and read-state handling; driver account-scoped local state. In-app notifications, not a verified background push service. |
| 13. Driver deletion | Authorized permanent login/profile removal; hard-delete only where no historical references; anonymized tombstone otherwise. Active shifts and deliveries block removal. |
| 14. Merchant deletion | Authorized removal, session invalidation, local Shopify credential/cache cleanup; preserve linked history with tombstone. Does not delete Shopify orders/store or revoke remote app installation. |
| 15. Show Journey | Repair Google Maps popup event binding and map setView compatibility. Test route display on actual dashboard. |
| 16. Regression/security | 49 backend tests passed (43 original plus 6 new); Python syntax and dashboard JSX parse checked. Flutter, dashboard full build, PostgreSQL and live integrations not validated here. |

## Safe local validation (Windows PowerShell)

Extract to a NEW directory. Do not overwrite the original repository or copy its production credentials/database into this QA directory.

```powershell
$root = 'C:\KRIYA360_V2004_QA'
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\KRIYA360_V2004_Updated_Source.zip" -DestinationPath $root
cd "$root\backend"
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = 'sqlite://'
$env:DEMO_SEED = 'true'
& .\.venv\Scripts\python.exe -m pytest -q
cd "$root\driver_app"
flutter pub get
flutter analyze --no-fatal-infos --no-fatal-warnings
flutter test
cd "$root\dashboard"
npm ci
npm run build
```

Run tests in a fresh PowerShell process without production service environment variables. Backend dependencies and Node packages require access to package repositories. Stop at any failed command; do not deploy. For Android local QA, launch the backend against a separate persistent SQLite QA database and use a debug build with `--dart-define=API_URL=http://127.0.0.1:8000` and `adb reverse tcp:8000 tcp:8000`. Never run destructive account tests against production accounts.

## Render production configuration and rollout

Back up the production database and persistent files before deployment. Preserve the existing database URL, JWT secrets, Shopify token encryption key, Shopify credentials, HTTPS callback URL and other production configuration. Do not commit secrets.

Check `KRIYA_RECOVERY_ENABLED=true`, `KRIYA_MERCHANT_ENABLED=true`, `SHOPIFY_ENABLED=true`, `DEMO_SEED=false`, existing `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`. The authenticated manager recovery status endpoint reports configuration readiness without exposing credentials. Verify real SMS and email delivery; provider charges may apply. The enabled flag alone does not establish provider readiness.

Review the source diff against baseline, stage only approved files, test a staging deployment and database schema compatibility (especially new tables), verify both mobile roles, then commit/push with explicit approval. Preserve Shopify read_orders and protected customer data configuration. Do not disconnect an existing store to test a new feature. For a production endpoint APK after backend deployment:

```powershell
cd C:\KRIYA360\driver_app
flutter build apk --release --build-number=2004 --dart-define=API_URL=https://kriya360.onrender.com
adb devices -l
adb install -r build\app\outputs\flutter-apk\app-release.apk
```

Use the established signing key. Do not uninstall an existing application without explicit consent. Roll back the deployment to the previous verified commit if needed; database backups are essential because code rollback does not undo account deletion. Verify the exact deployed Git commit and production API responses before distribution.

## Limitations

Backend tests ran with SQLite and mocked external services. No physical device, live Shopify, Twilio or SMTP tests were executed. Flutter SDK was unavailable; npm dependencies were unavailable for a full dashboard build. Verify all UI and deployment behavior before declaring completion. Historical GPS, operational and financial records may remain after account removal; review retention/privacy requirements separately. Local account removal does not revoke a remote Shopify installation. Enrollment upload cleanup failures are reported by the driver deletion endpoint. Legacy deactivate/suspend APIs remain for compatibility, but dashboard deletion uses the new endpoints. Old unscoped local GPS/notification caches are not migrated between accounts. Original audit inventory files are retained as baseline provenance; the new SHA256 manifest describes this snapshot.
