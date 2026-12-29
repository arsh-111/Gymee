# 3. Build the Android app from the web screens

The owner asked for a mobile app on 28 December 2026 and chose: reuse the web screens,
Android first, with notifications and a fingerprint or face lock.

## Ways considered

| Way | For | Against |
| --- | --- | --- |
| **Package the web screens with Capacitor (chosen)** | Every role works from the first version; one codebase; the same tests cover both | Apple sometimes rejects such apps (guideline 4.2), so iPhone may need native screens later |
| New screens in React Native | Smoothest feel, safest for Apple | Every feature built twice; members only at first |
| Open the hosted website inside an app | Almost no work | Does not open without internet; Capacitor does not support it for production |

## The app is the website, carried on the phone

`apps/web` is built a second time as plain files (`BUILD_FOR=app`), which ship inside the app.
`apps/android` holds the Android project. The app shows those files **under the website's own
address** (`APP_BASE_URL`), and only `/api` goes over the network (`MainActivity.java`).

So to the screens and to the server the app is the website. The HTTP-only session cookies,
photos, links, security policy and offline copies all work unchanged. No other site is allowed
to call the API, and no script can read a session.

The usual way gives the app an address of its own. The API must then accept calls from another
site, and the app must keep its own tokens: a second sign-in system to build and protect.

What follows from this:

- **Pages take an id from the query, not the path** (`/staff/members/view?id=`): a plain file
  cannot be made for a record that does not exist yet. `page.web.tsx` is a page only the website
  has, `page.app.tsx` only the app, and `page.tsx` both.
- **A new screen needs a new app version; a change to the API reaches every version at once.**
  Phones keep old versions for months, so the API only adds. Remove or rename something only
  when no version in use still asks for it.
- The website's address is fixed when the app is built. Changing it later signs everyone out of
  the app and loses workouts still waiting to be sent.

## Smaller decisions

- **Renewing a sign-in.** Phones lose signal, and a lost answer used to look like a stolen
  sign-in, which ended every session. The browser now sends the same `Idempotency-Key` until it
  gets an answer, and the server repeats itself.
- **Notifications** copy the WhatsApp messages a member already gets, in shorter words with no
  link or code. WhatsApp is the one that counts: a notification is sent once and never retried,
  and nothing that goes wrong with it can hold up a message. The phone's address belongs to its
  session, so signing out stops notifications at once. One phone notifies one person.
- **The lock** is our own small piece of Android code (`AppLock.java`). A plugin that works from
  the page would show the page first. It asks when the app opens, and again after a minute away.
  It protects a phone lying around unlocked. It is not a second password: the server does not
  know about it.
- **Paying** opens in the phone's browser, never inside the app, so people can see whose page
  they are typing into and UPI apps open as usual. The app learns only that they came back.
- **Google sign-in is hidden in the app**: Google refuses it inside an app's own screens.
- **The entrance screen stays on the website.** A gym opens it in the browser of the device at
  the door.

## Kept for later

- iPhone. It cannot show files from the phone under an https address, so the API would have to
  accept one more site. It also needs an Apple account and a Mac or a cloud build.
- Links in messages open the website. Opening them in the app needs the final web address.
- Asking people to update when their app is too old. Needed before the first change to the API
  that an old version cannot live with.
