# The Android app

The app is the website's screens, carried on the phone. Only `/api` goes over the internet. Why it is built this way: `docs/decisions/0003-android-app-from-the-web-screens.md`.

## Build it and try it

You need everything in the README, plus:

- **JDK 21**, with `JAVA_HOME` pointing at it.
- **The Android SDK**, with `ANDROID_HOME` pointing at it. Android Studio brings both. Without it, Google's command line tools are enough: accept the licences with `sdkmanager --licenses`, and the build fetches the rest.

```bash
make up && make migrate && make seed   # the server the app talks to
make app                               # about 3 minutes, longer the first time
adb install -r apps/android/app/build/outputs/apk/debug/app-debug.apk
adb reverse tcp:3000 tcp:3000          # the phone's localhost:3000 is now this computer's
```

`adb` is in the SDK's `platform-tools`. Use an emulator, or a phone on a USB cable with "USB debugging" on. The last line is needed again each time the phone is plugged in.

The app belongs to one website, set when it is built: `APP_BASE_URL=https://test.example.com make app`. A plain `http` address works only in this test build.

To run the browser tests against the app's own files: `make app-files`, then `npx vite preview -c tools/app-files.config.mjs` in `apps/web`, then `E2E_BASE_URL=http://localhost:3100 npx playwright test training home-screens --grep-invert "fees with receipts"`. The test left out opens a receipt, which the app shows in the phone's own viewer: it passes only on the website.

## Turn on notifications

Off until these steps are done: the app then does not offer them, and nothing else changes. They need a free Google Firebase project, owned by whoever owns the product.

1. In the [Firebase console](https://console.firebase.google.com), create a project. Google Analytics is not needed.
2. Add an Android app with the package name `com.jymee.app`. Download `google-services.json` and put it in `apps/android/app/`. Git ignores it.
3. In Project settings, Service accounts, choose **Generate new private key**. This file can send notifications to everyone, so treat it as a password: keep it in the host's secret store and nowhere else.
4. On the server, set `PUSH_PROVIDER=firebase` and `FIREBASE_SERVICE_ACCOUNT` to that file's contents on one line, which `node -p "JSON.stringify(require('./key.json'))"` prints. On your own computer both go in `.env`, followed by `make up`. Both files must come from the same project.
5. Build the app again. Sign in as a member, open the phone icon at the top, tick the notifications box, and send that member a message, such as a payment link.

Members get the notification beside the WhatsApp message, never instead of it. If sending fails, the team hears once a day through the alert `phone notifications are failing` (`alerts.md`).

## Put it on Google Play

Do this once the website has its final address: the app cannot move to another one later without signing everyone out.

**Once:**

1. Register a Play Console account, in the name of whoever owns the product. A new personal account must first run a closed test with at least 12 people for 14 days in a row ([Google's rule](https://support.google.com/googleplay/android-developer/answer/14151465)).
2. Check the app id, `com.jymee.app`. After the first upload it can never change.
3. Make the upload key. It proves that a new version comes from you, so keep the file and its password somewhere safe outside the project (`keytool` comes with the JDK):

   ```bash
   keytool -genkeypair -keystore jymee-upload.jks -alias jymee -keyalg RSA -keysize 4096 -validity 10000
   ```

4. Tell the build where it is, in your own `~/.gradle/gradle.properties`, never in the project. Write the path with forward slashes, on Windows too:

   ```properties
   JYMEE_UPLOAD_KEY_FILE=/safe/place/jymee-upload.jks
   JYMEE_UPLOAD_KEY_PASSWORD=...
   ```

**For every version:**

1. In `apps/android/app/build.gradle`, add 1 to `versionCode` and set `versionName`.
2. `NEXT_PUBLIC_SUPPORT_EMAIL=<address> APP_BASE_URL=https://<web host> make app task=bundleRelease`. The address shows in the app's own copy of the privacy notice.
3. Upload `apps/android/app/build/outputs/bundle/release/app-release.aab` to a test track first, and try it on a real phone: sign in, check in, pay, lock.

**What the store forms ask, and where the answer is:**

| Question | Answer |
| --- | --- |
| Privacy policy | `https://<web host>/privacy`, once a lawyer has checked it and the company's details are in it |
| A web address for deleting an account ([required](https://support.google.com/googleplay/android-developer/answer/13327111)) | The same page, under "Your rights and choices". In the app: Account, Delete account |
| What data is collected | The privacy notice lists it |
| Who it is for (Target audience and content) | 13 and over (`MIN_ACCOUNT_AGE`). Not made for children |
| [Health apps declaration](https://support.google.com/googleplay/android-developer/answer/14738291) | Activity and fitness. No medical features, and no data from Health Connect |
| Why it needs location | Attendance: read once when a member opens the app at the gym, never saved, never in the background |
| A sign-in for Google's reviewers | A member and an owner in a sample gym on the live site. Sign-in codes arrive on WhatsApp, so agree with Google's form how the reviewer gets one |

## What reaches people, and when

| You change | People get it |
| --- | --- |
| The API, prices, plans, wording of messages | At once, in every version of the app |
| A screen | On the website at once; in the app only after a new version is uploaded and their phone updates it |

**Old versions stay in use for months, so the API may only add.** Do not remove or rename a path or a field that an app on someone's phone still uses.

## When something goes wrong

| What you see | What it means |
| --- | --- |
| The build stops with "Connect timed out" | Java tries IPv6 first and this network has none. Set `JAVA_TOOL_OPTIONS=-Djava.net.preferIPv4Stack=true` |
| The app says it cannot reach the server, in a test build | `adb reverse tcp:3000 tcp:3000` is missing, or `make up` is not running |
| "Please update your phone" | The phone's "Android System WebView" is older than version 111. The page links to the update |
| The app closes when notifications are turned on | It was built without `google-services.json` but told it could notify. Run `make app` again, not only the Android part |
| A photo field opens the gallery, not the camera | The phone has no camera app that other apps may use. Choosing a picture still works |
| Someone is locked out by the app's lock | It accepts whatever unlocks their phone. Clearing the app's storage in the phone's settings removes the lock and signs them out |
