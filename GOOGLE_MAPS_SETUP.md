# KRIYA360 V2007 — Google Maps integration

This update extends the existing opt-in Google provider found in V2006. The original API contracts, GPS collection, attendance logic, authentication, SMS, Shopify and marketplace flows are retained. Leaflet/FlutterMap remain available for rollback when Google is not configured. A failed Google request is not silently billed through another provider.

## Windows local setup
1. Back up C:\KRIYA360 and its existing private configuration, database and uploads. Extract this ZIP to a separate directory first. Copy updated source files into the existing project without deleting its local data. Stop running services first. The archive omits runtime evidence uploads, dependency/build caches and local credentials; it is a source package, not a database backup.
2. In PowerShell from the updated root, run `powershell -ExecutionPolicy Bypass -File .\Configure-KRIYA360-GoogleMaps.ps1`. Paste the three keys at the masked prompts. Existing .env settings such as Twilio are preserved. This writes backend/.env, dashboard/.env.local and driver_app/android/maps.local.properties. Never commit these files. The web and Android keys are client-visible by design and must be restricted; the backend key must remain private.
3. Start backend in one PowerShell: `powershell -ExecutionPolicy Bypass -File .\scripts_start_backend.ps1`. Start dashboard in another: `powershell -ExecutionPolicy Bypass -File .\scripts_start_dashboard.ps1`. Restart after key changes. Run `npm ci` and `npm run build` in dashboard to verify production build.
4. For Android: run `powershell -ExecutionPolicy Bypass -File .\Build-KRIYA360-GoogleMaps.ps1`. Enter the actual reachable backend origin (e.g. https://kriya360.onrender.com if still deployed there). The build uses API_URL and KRIYA_GOOGLE_MAPS_ENABLED=true. APK: driver_app/build/app/outputs/flutter-apk/app-release.apk. Version code 2007. Existing release signing is debug signing; do not change signing without checking the installed app and Play signing configuration.
5. Verify Android restriction package `com.example.kriya360_driver` and SHA-1 of the actual signing certificate (`cd driver_app/android; .\gradlew.bat signingReport`). Web restriction must allow the actual Vite origin and production frontend domain. Backend IP restriction must match its actual outbound public IP, not a browser or private LAN address.

## API permissions
- Web: Maps JavaScript API.
- Android: Maps SDK for Android.
- Backend: Routes API, Places API (New), Geocoding API. Confirm exact API names in Console; the screenshot only established counts.
- Optional route matrix: set KRIYA_GOOGLE_MATRIX_ENABLED=true in backend environment if road-based allocation ranking is desired. Default false to limit billed requests; existing nearby GPS ranking stays intact. Route matrix shares Routes API.

## Deployment
Set KRIYA_MAP_PROVIDER=google, GOOGLE_MAPS_SERVER_API_KEY and optional KRIYA_GOOGLE_MATRIX_ENABLED on the backend host. For Docker Compose pass those variables in the shell or use `docker compose --env-file backend/.env up -d --build` (review existing deployment secrets separately). Set VITE_GOOGLE_MAPS_BROWSER_KEY at frontend build time and VITE_API_URL to the backend origin if it changes. Rebuild and redeploy dashboard; do not expose the backend key in Vite. Configure production domain and static outbound IP restrictions before live validation.

## Existing map workflow acceptance checklist
- Web destination selection and address search; office location selection and geofence radius; attendance and GPS evidence maps; overview fleet, custom photo markers and marker actions; live fleet and Show Journey, planned and recorded paths; route details, fastest/shortest labels and alternatives; SOS location, manager response route and Google Maps share URL; order allocation pickup/destination and driver markers, optional road ETA labels; standard, satellite, hybrid, terrain and dark map modes.
- Android delivery route map and external navigation; marketplace pin picker, nearby driver map, pickup/destination preview. Test tapping, markers, camera and permissions on a real device. Marketplace discovery continues to use existing GPS-based distance logic; it is not an invented Google Places driver database.
- Backend routes, emergency routes, route geometry and steps, place search, reverse geocoding, optional route matrix. Confirm Google source labels and verify no incorrect straight-line warning on Google routes. Test API denial/invalid restrictions and no-results responses. Existing public tracking intentionally exposes delivery status only and is unchanged.
- Test login, OTP, attendance, delivery, merchant/Shopify, and reports after deployment. Review Google Maps Platform terms for storage/use of route/geocoding results before production; this update preserves existing route persistence contracts.

## Verification and limits
Backend tests passed (52) in the sandbox; Google requests in those tests were mocked. Dashboard full build was blocked by uncached npm packages, and Flutter/Android SDK is unavailable here. No real Google key, live API requests, Android build or browser validation was performed. This source update is not a verified production release. The optional legacy map rollback remains intentionally. No real keys are bundled.
